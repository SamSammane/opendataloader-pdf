# Rebrand Checklist — opendataloader-pdf

> Companion to `docs/AI_READY_PLATFORM_PLAN.md`. Target name undecided —
> `{{BRAND}}` below. ~841 "opendataloader" occurrences total (excl.
> lockfiles); ~317 are the Java namespace.
>
> ⚠️ `content/docs/` auto-syncs to opendataloader.org on release
> (`.github/workflows/release.yml:135`, `sync-docs.yml`) — do NOT touch it
> until the new docs domain exists, and re-point the sync target repo
> (`opendataloader-project/opendataloader.org`) in the same PR.

## Recommended scope decision

Rebrand the **published artifact names, CLI names, and docs** first. The
internal Java namespace `org.opendataloader.pdf.*` (~317 refs, 100+ files +
directory moves) is invisible to users of the shaded jar and the
Python/Node wrappers — defer it (or keep it permanently) to minimize churn.

## 1. Published coordinates (needs name)

- [ ] Maven: groupId `org.opendataloader`, artifacts
      `opendataloader-pdf-parent/-core/-cli` (`java/pom.xml:24-25`,
      `java/opendataloader-pdf-core/pom.xml:25-31`,
      `java/opendataloader-pdf-cli/pom.xml`). Old Maven Central coordinates
      are immutable — publish relocation POMs.
- [ ] PyPI: `opendataloader-pdf`, `opendataloader-pdf-mcp`
      (`python/*/pyproject.toml`); module dir
      `src/opendataloader_pdf/`; console scripts `opendataloader-pdf`,
      `opendataloader-pdf-hybrid`, `opendataloader-pdf-mcp`.
- [ ] npm: `@opendataloader/pdf`, bin `opendataloader-pdf`
      (`node/opendataloader-pdf/package.json`); jar name reference
      `opendataloader-pdf-cli.jar` (`src/index.ts:15`, `src/cli.ts:11`,
      `python/.../runner.py:11`).
- [ ] After any CLI-name change: run `npm run sync` (regenerates
      `options.json` + Python/Node bindings — see `CLAUDE.md`).

## 2. Build & release pipeline

- [ ] `scripts/build-all.sh`, `build-java.sh/-python.sh/-node.sh`,
      `build-scripts/set_version.py`, `fetch_shaded_jar.py` — jar/artifact
      name strings.
- [ ] `.github/workflows/release.yml` (Maven Central + PyPI + npm deploy,
      GitHub Release, docs sync :73-139), `sync-docs.yml`,
      `test-benchmark.yml`.
- [ ] Benchmark repo reference `opendataloader-bench` (`scripts/bench.sh`).

## 3. Domains, org, metadata

- [ ] `opendataloader.org` (~32 refs in `README.md`, `content/docs/*.mdx`) —
      new domain + redirects.
- [ ] GitHub org URLs `github.com/opendataloader-project/*` in README badges,
      `pyproject.toml`, `package.json`.
- [ ] Author/contact `open.dataloader@hancom.com` (`java/pom.xml:42-43`).
      Apache-2.0 LICENSE/NOTICE and "Hancom Inc." copyright headers must be
      **retained** — rebrand adds names, never removes attribution.

## 4. Java namespace (optional, deferred)

- [ ] `org.opendataloader.pdf.*` → `{{brand}}.pdf.*`: ~100+ files, directory
      moves, `Main-Class` in shade config, reflection/service-loader refs.
      Do only if brand purity of the library API matters.

## 5. Non-items (verified absent)

- No env vars carry the brand (no `OPENDATALOADER_*` anywhere).
- No Docker images exist yet — the platform's new `pdf-service` image (see
  plan §4.1) should be born under `{{BRAND}}` naming from day one.
