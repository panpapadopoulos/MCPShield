"""Reconstruct exact development training inputs offline; never train or download."""
import argparse
import hashlib
import json
from pathlib import Path

from .cli import read
from .data import digest
from .expansion import generate as expand
from .reviews import export_review
from .train_llm_development import prepare
from shield.dataset import generate, load_authored_cases

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / 'data/reproduction/development-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def reconstruct(raw_path, raw_manifest, *, bundle=BUNDLE):
    """Validate bytes, grouping and model inputs without importing ML packages."""
    bundle = Path(bundle)
    manifest = read(bundle / 'manifest.json')
    if manifest.get('schema') != 'development-reproduction-inputs-v1':
        raise ValueError('Unsupported reproduction manifest')
    if (manifest.get('human_attestation') is not False or
            manifest.get('independent_attestation') is not False or
            manifest.get('evidence_kind') != 'LLM_ASSISTED_DEVELOPMENT_ONLY'):
        raise ValueError('Only disclosed LLM-assisted development inputs supported')
    files = ('llm-assisted-suggestions.json', 'splits.json')
    blobs = {name: (bundle / name).read_bytes() for name in files}
    if set(manifest['files']) != set(files) or any(
            sha(blobs[name]) != manifest['files'][name] for name in files):
        raise ValueError('Packaged input checksum mismatch')

    # Validate the corpus against the project's pinned digest before generation.
    historical = generate(raw_path, raw_manifest) + load_authored_cases()
    dataset = expand(raw_path, raw_manifest, historical)
    form = export_review(dataset, 'reviewer-A', opaque_ids=True)
    inputs = {
        'dataset': encode(dataset),
        'splits': blobs['splits.json'],
        # Original training used Windows write_text; reproduce those bytes on POSIX too.
        'historical': json.dumps(historical, indent=2, ensure_ascii=False).replace('\n', '\r\n').encode('utf-8'),
        'llm_suggestions': blobs['llm-assisted-suggestions.json'],
        'blind_form': encode(form),
    }
    hashes = {name: sha(raw) for name, raw in inputs.items()}
    recorded = read(ROOT / 'artifacts/development-v1/minilm/provenance.json')['input_file_sha256']
    if hashes != recorded or hashes != manifest['expected_input_file_sha256']:
        raise ValueError('Regenerated inputs differ from original training provenance')
    partitions, allocation, counts = prepare(
        dataset, json.loads(inputs['splits']), historical,
        json.loads(inputs['llm_suggestions']), form, hashes['blind_form'])
    if digest(allocation) != manifest['expected_allocation_sha256']:
        raise ValueError('Feature/target allocation differs from original training')
    report = {
        'status': 'INPUTS_VERIFIED_NOT_TRAINED',
        'evidence_kind': 'LLM_ASSISTED_DEVELOPMENT_ONLY',
        'input_file_sha256': hashes, 'allocation_sha256': digest(allocation),
        'episodes': len(dataset['episodes']), 'boundaries': len(allocation),
        'class_support': counts,
        'partition_sizes': {name: len(rows['label']) for name, rows in partitions.items()},
        'human_review': 'NOT COMPLETED', 'final_test': 'NOT ACCESSED',
    }
    return inputs, report


def materialize(raw_path, raw_manifest, output, *, bundle=BUNDLE):
    output = Path(output)
    if output.exists():
        raise ValueError('Use a fresh output directory; never overwrite evidence')
    inputs, report = reconstruct(raw_path, raw_manifest, bundle=bundle)
    output.mkdir(parents=True, exist_ok=False)
    names = {'dataset': 'dataset.json', 'splits': 'splits.json',
             'historical': 'historical.json', 'llm_suggestions': 'llm-assisted-suggestions.json',
             'blind_form': 'blind-form.json'}
    for key, name in names.items():
        with (output / name).open('xb') as stream:
            stream.write(inputs[key])
    with (output / 'readiness.json').open('xb') as stream:
        stream.write(encode(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', default='data/raw/mcpcorpus_servers.json')
    parser.add_argument('--raw-manifest', default='data/raw/manifest.json')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(materialize(args.raw, args.raw_manifest, args.output), indent=2))


if __name__ == '__main__':
    main()
