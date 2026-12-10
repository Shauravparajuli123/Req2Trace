#!/usr/bin/env python3
"""Minimal, non-training DoCIT -> shared requirements pipeline adapter.

Modes:
  live: compare current requirements against *supplied* code artifacts using
        DoCIT Phase-1's no-context TF-IDF preprocessing/scoring approach.
  saved: retrieve precomputed DoCIT benchmark ranks using an explicit ID map.

Neither mode verifies a requirement-to-code relationship. Generated trace links
remain candidates for human review. Original inputs are not modified.
"""
from __future__ import annotations

import argparse
import copy
import csv
import gzip
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


def docit_tokens(text: str) -> str:
    """Same token-normalization rules as DoCIT_Phase_1/run_experiment.py."""
    text = unicodedata.normalize('NFC', text)
    text = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', text)
    text = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1 \2', text)
    return ' '.join(re.findall(r'[^\W_]+', text.casefold()))


def req_identity(record: dict) -> tuple[str, int, str]:
    """Return stable requirement ID, explicit revision and canonical versioned key."""
    ident = record.get('requirement_id') or record.get('id')
    if not isinstance(ident, str) or not ident.strip():
        raise ValueError('Requirement needs a nonempty requirement_id or id')
    ident = ident.strip()
    embedded = re.fullmatch(r'(.+)@v([1-9][0-9]*)', ident)
    revision = record.get('revision')
    if embedded:
        ident = embedded.group(1)
        parsed = int(embedded.group(2))
        if revision is not None and revision != parsed:
            raise ValueError('Embedded @vN and revision disagree')
        revision = parsed
    if type(revision) is not int or revision < 1:
        raise ValueError(f'{ident}: explicit positive integer revision required')
    return ident, revision, f'{ident}@v{revision}'


def select_requirements(bundle: dict) -> list[dict]:
    """Use latest approved refinement per ID, otherwise original requirement."""
    originals = bundle.get('requirements', [])
    refined = bundle.get('refined_requirements', [])
    if not isinstance(originals, list) or not isinstance(refined, list):
        raise ValueError('requirements and refined_requirements must be lists')
    all_items = []
    for record in originals:
        if not isinstance(record, dict):
            raise ValueError('Requirement record must be an object')
        all_items.append((record, False))
    for record in refined:
        if not isinstance(record, dict):
            raise ValueError('Refined requirement record must be an object')
        if record.get('approval_status') == 'approved':
            all_items.append((record, True))

    chosen: dict[str, tuple[tuple[int, int], dict]] = {}
    for record, approved in all_items:
        name, revision, key = req_identity(record)
        if not isinstance(record.get('text'), str) or not record['text'].strip():
            raise ValueError(f'{key}: requirement text is empty')
        priority = (revision, int(approved))
        if name not in chosen or priority > chosen[name][0]:
            chosen[name] = (priority, record)
    return [pair[1] for _, pair in sorted(chosen.items())]


def gather_code_artifacts(bundle: dict, extra: list[dict] | None = None) -> tuple[list[dict], list[str]]:
    """Do not read arbitrary disk paths or invent missing code content."""
    mixed = [*(bundle.get('code_skeletons') or []), *(bundle.get('artifacts') or []), *(extra or [])]
    by_id: dict[str, dict] = {}
    skipped = []
    for record in mixed:
        if not isinstance(record, dict):
            raise ValueError('Each artifact must be a JSON object')
        kind = record.get('artifact_type') or record.get('type', 'code')
        if kind not in ('code', 'code_skeleton', 'source_file'):
            continue
        ident = record.get('artifact_id') or record.get('id')
        if not isinstance(ident, str) or not ident.strip():
            raise ValueError('Code artifact lacks artifact_id')
        if ident in by_id:
            raise ValueError(f'Duplicate code artifact ID: {ident}')
        by_id[ident] = record
    usable = []
    for ident, record in sorted(by_id.items()):
        content = record.get('content')
        if not isinstance(content, str) or not content.strip():
            skipped.append(ident)
            continue
        usable.append(record)
    return usable, skipped


def live_candidates(bundle: dict, requirements: list[dict], *, artifacts: list[dict] | None,
                    top_k: int, min_cosine: float) -> tuple[list[dict], dict]:
    """DoCIT-style lexical no-context retrieval, NOT deep-learning inference."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    code, skipped = gather_code_artifacts(bundle, artifacts)
    if not code:
        return [], {'reason': 'no_code_artifact_content', 'skipped_artifact_ids': skipped}
    if not requirements:
        return [], {'reason': 'no_requirements', 'skipped_artifact_ids': skipped}
    if not 0 <= min_cosine <= 1:
        raise ValueError('min_cosine must be between 0 and 1')
    corpus = [docit_tokens((r.get('file_path') or r.get('artifact_id') or r.get('id')) + '\n' + r['content'])
              for r in code]
    if not any(corpus):
        return [], {'reason': 'no_indexable_code_tokens', 'skipped_artifact_ids': skipped}
    names = [docit_tokens(r['text']) for r in requirements]
    vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2), sublinear_tf=True)
    code_vectors = vectorizer.fit_transform(corpus)
    cosine_matrix = (vectorizer.transform(names) @ code_vectors.T).toarray()
    # Exact DoCIT Phase-1 row-wise min-max scaling, also retain raw cosine.
    scores_min = cosine_matrix.min(axis=1, keepdims=True)
    ranges = cosine_matrix.max(axis=1, keepdims=True) - scores_min
    import numpy as np
    scores = np.divide(cosine_matrix - scores_min, ranges, out=np.zeros_like(cosine_matrix), where=ranges > 0)
    proposed = []
    for idx, record in enumerate(requirements):
        _, _, source = req_identity(record)
        ranked = sorted(range(len(code)), key=lambda i: (-cosine_matrix[idx, i], code[i].get('artifact_id', code[i].get('id'))))
        position = 0
        for i in ranked:
            cosine = float(cosine_matrix[idx, i])
            if cosine <= 0 or cosine < min_cosine:
                continue
            position += 1
            if position > top_k:
                break
            a = code[i]
            proposed.append({
                'source_id': source,
                'target_id': a.get('artifact_id') or a['id'],
                'relation': 'implemented_by',
                'status': 'candidate',
                'score': float(scores[idx, i]),
                'extensions': {
                    'provider': 'DoCIT-style no-context TF-IDF (adapter)',
                    'method': 'no_context',
                    'raw_cosine_similarity': cosine,
                    'rank': position,
                    'artifact_path': a.get('file_path'),
                    'human_review_required': True,
                    'note': 'Lexical candidate only; not a verified or calibrated link',
                }
            })
    return proposed, {'reason': None, 'skipped_artifact_ids': skipped,
                      'method': 'no_context', 'artifact_count_scored': len(code)}


def saved_candidates(requirements: list[dict], *, rankings_path: Path, id_map: dict,
                     project: str, method: str, top_k: int) -> tuple[list[dict], dict]:
    """Read DoCIT ranks without leaking recorded_link (benchmark gold labels)."""
    if not rankings_path.is_file():
        raise FileNotFoundError(f'Rankings not found: {rankings_path}')
    query_map: dict[str, str] = {}
    for record in requirements:
        _, _, source = req_identity(record)
        info = id_map.get(source)
        if info is None:
            continue
        if not isinstance(info, dict) or info.get('project') != project or not info.get('requirement'):
            raise ValueError(f'Explicit map for {source} must name selected project and requirement')
        query_map[info['requirement']] = source
    if len(query_map) != sum(1 for r in requirements if req_identity(r)[2] in id_map):
        raise ValueError('Two pipeline requirements map to same DoCIT benchmark requirement')
    if not query_map:
        return [], {'reason': 'no_explicit_benchmark_id_match', 'unmapped_requirements': [
            req_identity(r)[2] for r in requirements]}
    opener = gzip.open if rankings_path.suffix == '.gz' else open
    proposed = []
    found: set[str] = set()
    with opener(rankings_path, mode='rt', encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        fields = {'project', 'method', 'requirement', 'rank', 'target', 'score'}
        if not fields <= set(reader.fieldnames or []):
            raise ValueError(f'Expected DoCIT columns: {sorted(fields)}')
        for row in reader:
            if row['project'] != project or row['method'] != method or row['requirement'] not in query_map:
                continue
            rank = int(row['rank'])
            if rank > top_k:
                continue
            source = query_map[row['requirement']]
            found.add(source)
            proposed.append({
                'source_id': source,
                'target_id': f'{project}:{row["target"]}',
                'relation': 'implemented_by',
                'status': 'candidate',
                'score': float(row['score']),
                'extensions': {
                    'provider': 'DoCIT archived benchmark ranking',
                    'project': project,
                    'benchmark_requirement': row['requirement'],
                    'method': method,
                    'rank': rank,
                    'human_review_required': True,
                    'note': 'Archived benchmark candidate; do not apply to unrelated live requirements',
                },
            })
    missing = sorted(set(query_map.values()) - found)
    return proposed, {'reason': None if found else 'mapped_benchmark_rows_not_found',
                      'unmapped_requirements': [req_identity(r)[2] for r in requirements
                                                 if req_identity(r)[2] not in id_map],
                      'mapped_but_no_ranks': missing}


def make_impact_reports(bundle: dict, new_links: list[dict]) -> list[dict]:
    """Flag candidate downstream impacts; never assert a change is fully verified."""
    links = [*(bundle.get('trace_links') or []), *new_links]
    reports = []
    for idx, change in enumerate(bundle.get('changes') or [], 1):
        if not isinstance(change, dict):
            continue
        reqid = change.get('requirement_id')
        old = change.get('from_revision')
        if not reqid or type(old) is not int:
            continue
        old_key = f'{reqid}@v{old}'
        affected = sorted({l['target_id'] for l in links if l.get('source_id') == old_key})
        reports.append({
            'impact_id': f'DOCIT-IMPACT-{idx:04d}',
            'change_id': change.get('change_id', f'CHANGE-{idx:04d}'),
            'affected_artifact_ids': affected,
            'reason': ('Existing candidate/recorded trace links to the old revision require review; '
                       'absence of links does not establish absence of impact'),
            'status': 'needs_review',
        })
    return reports


def integrate_bundle(bundle: dict, *, mode: str = 'live', artifacts: list[dict] | None = None,
                     rankings_path: str | Path | None = None, id_map: dict | None = None,
                     project: str = 'iTrust', method: str = 'no_context',
                     top_k: int = 5, min_cosine: float = 0.05) -> dict:
    """Return a COPY of the bundle, with candidate trace links and diagnostics."""
    if not isinstance(bundle, dict):
        raise ValueError('bundle must be a JSON object')
    if not 1 <= top_k <= 100:
        raise ValueError('top_k must be in 1..100')
    requirements = select_requirements(bundle)
    if mode == 'live':
        proposed, notes = live_candidates(bundle, requirements, artifacts=artifacts,
                                          top_k=top_k, min_cosine=min_cosine)
    elif mode == 'saved':
        if rankings_path is None or id_map is None:
            raise ValueError('saved mode requires rankings_path and explicit id_map')
        proposed, notes = saved_candidates(requirements, rankings_path=Path(rankings_path),
                                           id_map=id_map, project=project,
                                           method=method, top_k=top_k)
    else:
        raise ValueError('mode must be live or saved')
    result = copy.deepcopy(bundle)
    existing_links = list(result.get('trace_links') or [])
    existing_keys = {(l.get('source_id'), l.get('target_id'), l.get('relation')) for l in existing_links}
    new_links = []
    count = 0
    for link in proposed:
        key = link['source_id'], link['target_id'], link['relation']
        if key in existing_keys:
            continue
        count += 1
        link['trace_id'] = f'DOCIT-CANDIDATE-{count:05d}'
        new_links.append(link)
        existing_keys.add(key)
    existing_trace_ids = {l.get('trace_id') for l in existing_links}
    for l in new_links:
        if l['trace_id'] in existing_trace_ids:
            raise ValueError(f'Trace ID collision: {l["trace_id"]}; change prefix before integration')
    result['trace_links'] = [*existing_links, *new_links]
    covered = {l['source_id'] for l in result['trace_links']
               if l.get('status') in ('candidate', 'verified')}
    scoped = [req_identity(r)[2] for r in requirements]
    result['docit_traceability_report'] = {
        'mode': mode,
        'status': 'candidate_links_only',
        'requirements_evaluated': len(scoped),
        'new_candidate_links': len(new_links),
        'requirements_without_any_candidate_link': [r for r in scoped if r not in covered],
        'notes': notes,
        'limitation': 'No accepted traceability or completeness claim without review and reference links',
    }
    if bundle.get('changes'):
        result['impact_reports'] = [*(result.get('impact_reports') or []),
                                    *make_impact_reports(bundle, new_links)]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path, help='Shared pipeline JSON bundle')
    parser.add_argument('--out', required=True, type=Path, help='New output JSON; inputs unchanged')
    parser.add_argument('--mode', choices=['live', 'saved'], default='live')
    parser.add_argument('--artifacts', type=Path, help='Optional JSON list of code artifacts for live mode')
    parser.add_argument('--rankings', type=Path, help='DoCIT ranked_candidates.csv.gz for saved mode')
    parser.add_argument('--id-map', type=Path, help='Explicit pipeline-ID to DoCIT benchmark-ID JSON')
    parser.add_argument('--project', choices=['iTrust', 'eTour', 'SMOS'], default='iTrust')
    parser.add_argument('--method', default='no_context')
    parser.add_argument('--top-k', type=int, default=5)
    parser.add_argument('--min-cosine', type=float, default=0.05)
    args = parser.parse_args()
    if args.bundle.resolve() == args.out.resolve():
        parser.error('--out must not overwrite --bundle')
    bundle = json.loads(args.bundle.read_text(encoding='utf-8'))
    artifacts = None
    if args.artifacts:
        supplied = json.loads(args.artifacts.read_text(encoding='utf-8'))
        if not isinstance(supplied, list):
            parser.error('--artifacts JSON must be a list')
        artifacts = supplied
    id_map = json.loads(args.id_map.read_text(encoding='utf-8')) if args.id_map else None
    output = integrate_bundle(bundle, mode=args.mode, artifacts=artifacts,
                              rankings_path=args.rankings, id_map=id_map,
                              project=args.project, method=args.method,
                              top_k=args.top_k, min_cosine=args.min_cosine)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(output['docit_traceability_report'], indent=2))
    print(f'Wrote {args.out}')


if __name__ == '__main__':
    main()
