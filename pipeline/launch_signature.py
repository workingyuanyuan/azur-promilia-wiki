"""The fingerprints of the launch-build data that records/launch.json was built from. Shared by
pipeline/build_launch.py (writes them) and pipeline/upstream.py (compares them); it needs only
the standard library, because pnpm upstream runs without the build's packages."""


def launch_signature(tw_manifest):
    """{name: fingerprint} from promilia's Taiwan-text manifest: the mainland files it was built
    from (cnFilesSha256), the Taiwan client's tables, and the two package numbers."""
    sig, tgt = tw_manifest['sourceSignature'], tw_manifest['targetSource']
    out = {'cn_package': sig['cnPackageVersion'], 'tw_package': tgt['packageVersion']}
    out.update({f'cn/{k}': v for k, v in sig['cnFilesSha256'].items()})
    out.update({f'tw/{k}': v for k, v in {**tgt.get('configTableHashes', {}), **tgt.get('langTableHashes', {})}.items()})
    return out
