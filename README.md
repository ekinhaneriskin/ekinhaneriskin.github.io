# Ekinhan Eriskin — Academic Website | v5.6 — photography and SDG update

This is the consolidated release. No earlier ZIP or patch is needed.

## Install in the existing GitHub repository

1. Back up the existing repository before uploading. Extract this ZIP and copy its contents into the repository root, including the hidden `.github` directory and `.gitignore`. Keep the directory structure.
2. **Keep your existing `background.jpg`, `background2.jpeg`, `foto.jpeg`, `icon.ico`, `CNAME`, and any permitted files in `papers/`.** Original images and the existing custom-domain file were not supplied, so they are not included in this ZIP. Do not delete unrelated existing assets or change DNS settings. The site has a fallback for missing photographs.
3. If the live `publications.json` or `editorial.json` contains more recent data or manual edits than the included snapshot, keep the live version instead of overwriting it. This ZIP includes 29 publication records from the supplied archive and editorial additions, including nine records with existing SDG assignments. No current API snapshot is claimed. The builder supports the old list format and the current object format.
4. GitHub → Settings → Pages → Build and deployment → Source: **GitHub Actions**. Keep the existing custom domain. Replace `.github/workflows/update_pubs.yml`; disable any separate older publication/Pages workflows to avoid competing deployments.
5. Keep existing repository secrets in Settings → Secrets and variables → Actions. Nothing secret is included in the ZIP.
6. Commit the files. In Actions → **Update publications and deploy website** → Run workflow, choose the default branch. The first manual run retrieves publications and SDG suggestions, builds the site and deploys it. Pushes also trigger a static build, without querying the APIs.

## Configuration

| Repository secret | Purpose |
|---|---|
| `SCOPUS_API_KEY` | Existing Scopus publication retrieval and author metrics |
| `OPENALEX_API_KEY` | OpenAlex DOI, abstract and SDG lookup; already configured by the site owner |
| `WOS_API_KEY` | Optional, only after Clarivate approves Starter API access |
| `SCOPUS_INST_TOKEN` | Optional, if applicable to Elsevier institutional authorization |

ORCID, Crossref and Aurora require no additional secret for this implementation. API access and publication/display rights depend on each provider's terms. Do not commit API keys or put them in HTML. Confirm the applicable licences allow the requested retrieval, public storage and display.

`SHOW_SCOPUS_METRICS` is an optional repository **variable**, not a secret. Leave it unset unless the Scopus API licence permits public storage and display of author metrics. Set it to `true` and run the workflow only after verifying permission. Complete API-returned citations, h-index and document count will then appear; absent or incomplete metrics will be hidden. No author-reported fallback is used.

## Operation

- Daily refresh: 02:23 UTC (05:23 Türkiye). GitHub may delay scheduled workflows. The updater discovers newly indexed Scopus publications, updates citations and retrieves missing metadata; it does not remove old records just because an API fails or omits them.
- WoS is optional: when a valid Starter API key is present, it discovers publications using author identifiers and checks existing DOI records. Without the key, ORCID supplies available WoS accession numbers and new publications with a WoS identifier. ORCID cannot guarantee complete coverage or retrieve live WoS citations. WoS and Scopus filters are independent; “only” describes the locally recorded evidence, not proof of exclusion from another index.
- DOI, Scopus identifiers and normalized titles are used to match records. Crossref can fill missing bibliographic fields. The build creates static, searchable HTML with compact, automatically initialized PlumX widgets and clickable DOI links. Live PlumX metrics are supplied by the external service.
- `publications.json` stores the publication archive, independent source citations, SDG assignments and classification provenance. The updater preserves manually added fields. `editorial.json` stores featured research, summaries, video and repository links, and optional approved manuscript permissions. The updater does not edit it. The publication JSON is not deployed as a website download; it is still visible in a public repository.
- SDG logos only: goal names and provenance are provided on hover. OpenAlex supplies DOI-based SDG scores and abstract text where available; Aurora and its Elsevier-based model independently classify title and abstract. Text is sent to those public endpoints but abstracts are not stored by this script. OpenAlex published SDG labels are retained independently, with source attribution. The two Aurora-hosted models can add a goal when both scores are at least 0.80 and an abstract is available. Crossref supplies an abstract fallback where available. Single-model Aurora suggestions are reported for review, not displayed. Scores are model-specific and not calibrated probabilities. Each automatic goal carries its own source. API failures do not erase existing labels.
- Existing `sdg` arrays (including an intentional `[]`) without automatic provenance are protected. For a manual override of an automatically classified paper, set `"sdg": [9, 12]` and `"sdg_manual": true`. To return to automatic classification, remove `sdg`, `sdg_manual`, `sdg_source` and `sdg_classification` from that paper. Successful automated classifications are cached for 90 days, review cases for 30 days and errors for one day. The `force_sdg_refresh` manual workflow input bypasses caching, not manual protection.
- Review the Actions run artifact `sdg-classification-report`. It records the scores, recommendations and errors; it is not deployed or committed. Live Aurora response format and authenticated API access still require verification on the first GitHub run. Unexpected responses are flagged rather than interpreted as SDG assignments.
- For approved author manuscripts only, use the `access` configuration in `editorial.json`: `kind: approved_file`, `approved: true`, `path: papers/filename.pdf`, `version`, `release_on` (ISO date), `license`, and `notice`. Check the specific publisher agreement and required notices first. **Never commit an embargoed or unauthorized PDF to a public repository**, even if the link is hidden. Ordinary publisher access uses DOI links only.

## Design and customization

The site defaults to dark mode, with an optional light mode, rotating original photographs, the research tagline, centered section navigation and an always-visible back-to-top button. Featured research has summaries; the publication list does not. The site displays the institutional email, FIDE profile, academic profile links and research repositories. Copyright starts at 2020 and the end year is dynamic. No personal Gmail address is included in the package.

Make permanent HTML/CSS changes in `tools/index.template.html`, and publication layout changes in `tools/build.py`. `index.html` is generated and may be overwritten by the next build. Update editorial content in `editorial.json`.

## Local preview and checks

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python tools/build.py --stage
python -m http.server 8000 --directory _site
```

Open http://localhost:8000. No API key is needed for tests or preview. The `_site/` folder is generated automatically and is not distributed. Live API credentials, deployment, original photos, and external widget/icon loading are not verified by the local tests.

If a workflow fails, inspect its log. Share only error messages or the SDG report, never credentials. Keep the latest live publication/editorial data when installing future releases.

## v5.6 update of an existing website

Upload the files in the update archive, maintaining paths. Do not replace the live publication/editorial JSON, photos, favicon, CNAME or API settings. The existing workflow builds `index.html` from the updated template on push. Then manually run **Update publications and deploy website**, with `force_sdg_refresh` enabled, and inspect the `sdg-classification-report` artifact. The classifier version change also invalidates v1 caches. The full-height hero restores the original centre/cover photo positioning; your portrait is now in About and uses its native aspect ratio. No actual photograph files are in this archive.


## v5.7 — Automatic GitHub repository discovery

The workflow retrieves owned public repositories from the GitHub REST API on every scheduled, manual and push build. No additional API key is needed. It excludes forks, `ekinhaneriskin.github.io` and the account's profile README repository `ekinhaneriskin`. Archived public repositories are retained and labelled Archived. New entries use GitHub's description and language; existing curated titles and descriptions in `editorial.json` take precedence. Successful snapshots are committed to `repositories.json`; the generated HTML is the only repository listing deployed to the website. API failures preserve the last successful snapshot; before the first successful sync, the site uses the existing curated list with exclusions. If a repository becomes private or is deleted, it disappears after the next successful sync.

To hide more repositories, add a top-level array to your existing `editorial.json`, e.g. `"exclude_repositories": ["example-repo"]`. Do not replace your existing editorial or publication data. The list is not a licence check; review public repositories for material appropriate for your academic site.

### v5.9 — Publication presentation and SDG diagnostics

- Selected research now includes only papers with a valid HTTPS video URL in `editorial.json` (existing feature order first, followed by additional video papers).
- Positive Scopus citation counts appear as the original-style green `Cited: n` badge; zero or unavailable counts are hidden. WoS citation counts remain separate. Research code links are removed from the publication list, not from the software or featured sections.
- OpenAlex uses the documented `api_key` query parameter and an exact DOI filter fallback for HTTP 400/404. Credentials are not printed. No new key is required.
- SDG cache version bumped: first scheduled/manual refresh rechecks old results. All returned OpenAlex labels are eligible independently of Aurora; manual assignments are still protected. No guessed SDGs are inserted.
- The Actions run Summary now shows per-DOI OpenAlex lookup status, returned labels, displayed labels, and manual override status. The JSON report still includes individual errors and Aurora results. A push rebuild alone does not refresh publication data. Run the workflow manually with `force_sdg_refresh` enabled to verify. If a paper has `no_labels`, the provider returned an empty list; if it has `authentication_error`, check the existing repository secret. `not_found` means no unique exact DOI match; `error` requires examining the report.
- Upload only the five update files in their matching locations. Do not overwrite your live JSON archives or the existing `.github` workflow. Current API results must be verified on GitHub; local tests use mock responses.

### v5.12 — Manual SDGs supplement automatic assignments

Existing nonempty manual SDG assignments migrate automatically to `sdg_manual_goals` and `sdg_mode: add`. `sdg` is the generated union of these manual goals and accepted automatic classifications. Source-specific hover labels distinguish manual and automatic goals. Existing intentional empty manual overrides remain in `replace` mode.

To edit manual goals after migration, set `sdg_manual_goals` to the desired list and `sdg_mode` to `add` (supplement) or `replace` (strict manual override). To return to automatic-only classification, remove `sdg`, `sdg_manual`, `sdg_manual_goals`, `sdg_mode`, `sdg_sources`, `sdg_source`, and `sdg_classification` for that record. Do not edit the generated combined `sdg` list after migration. A new classifier version invalidates earlier cached classifications; run the workflow manually with `force_sdg_refresh` to apply the change immediately. Keep the live publication and editorial JSON files.

### v5.13 — DOI-only public bibliography and duplicate consolidation

Only structurally valid DOI records are rendered. The source archive retains records without DOIs for future metadata recovery. Exact DOI duplicates are normalized and merged before source refresh and again before SDG classification; the static builder independently deduplicates and filters the rendered records. Citation counts are not summed. Existing metadata and manual SDG assignments are preserved, with explicit replacement mode taking precedence; conflicting nonempty metadata otherwise retains the first record unless fresher dated citation metadata is available. DOI validity is syntactic, not an additional live DOI resolution check.

## v5.14 — Publication metadata and compact bibliography

Install this patch over v5.13 (retain all live JSON files, photos, secrets and the existing workflow). The ZIP contains no hidden files. Replace `updater.py`, `tools/build.py`, `tools/index.template.html`; add `tools/publication_metadata.py`, `tools/citation_display.py`, `tests/test_publication_metadata.py`; update this README. After committing all files, start a **new manual workflow run** to populate the metadata. A push-only run rebuilds from the cached archive; `force_sdg_refresh` is not necessary for the new metadata.

- Crossref exact-DOI metadata: publication type, ordered authors (for missing/incomplete author lists and citation export), volume, issue, pages/article number, publisher, editors. The displayed existing complete author list is preserved, with Ekinhan Eriskin highlighted. OpenAlex exact-DOI metadata: topics, primary subfield, OA status, FWCI, normalized citation percentile and official top-cited flags. Both sources are cached independently inside `publications.json` (`publication_metadata`), Crossref for 90 days and OpenAlex for 7 days. Failed requests preserve the last valid snapshot. No additional API key is needed; no credentials or abstracts are saved by this module.
- Research topic filters use grouped OpenAlex topic names; unmatched subjects fall back to the source primary subfield. The publication record displays up to two original topic names. Publication types use Crossref first, OpenAlex as fallback. Unknown values stay absent, not guessed. Open Access appears only on affirmative OpenAlex data or a documented existing editorial publisher OA record.
- The Top 1% / Top 10% label requires the explicit OpenAlex flag, positive citations, available percentile and the completed publication-year-plus-three-years window (conservatively using the later of the archive and OpenAlex years). FWCI and percentile appear only inside Cite, not as permanent badges. Source and check date are retained. Missing values are hidden.
- Cite provides copyable plain-text APA-style, BibTeX and RIS when structured Crossref author metadata is available. These are locally generated exports, not authoritative publisher-formatted references; verify formatting and completeness before submission. If structured author metadata is absent, the existing bibliographic citation remains copyable and Crossref export links are supplied instead. Clipboard failure selects the text for manual copying.
- DOI-only deduplication, Scopus/WoS/TR Dizin filters and citation counts, SDG logos and source policy, PlumX, video-only selected research, repository automation and page design remain unchanged. Metadata can be populated without forcing an SDG refresh. GitHub Actions summary reports metadata source updates/failures independently.
- Validation: 56 automated tests passed. Chromium exercised topic/type filtering, reset, citation panel, clipboard success/manual selection fallback and no horizontal overflow at 1280, 768, 390 and 320 pixels using synthetic metadata in a temporary test archive. No synthetic metadata is included in the release. Live API responses, public deployment and actual widget loading still require verification. The local HTML preview uses an older archive snapshot (27 DOI records), so it does not reflect the live publication count or the yet-to-be-retrieved metadata.

## v5.15 — ORCID Public API, independent discovery and collaborator profiles

### Deployment (update, not a fresh archive)

This consolidated code package contains all Python modules, the HTML template, tests, requirements and workflow. **Keep the live `publications.json`, `editorial.json`, `repositories.json`, existing `collaborators.json` / `collaborator_overrides.json` (if any), all photographs, favicon, CNAME and approved PDFs.** Do not replace them with a local preview database. The new index.html is built by GitHub Actions. Browser upload can reject hidden files: edit `.github/workflows/update_pubs.yml` directly using the supplied standalone workflow file. Keep Pages source = GitHub Actions. Existing .gitignore may be retained. Commit the files and launch a NEW manual run (not a rerun of an old commit).

Existing secrets: `SCOPUS_API_KEY`, `OPENALEX_API_KEY`, optional `WOS_API_KEY` and `SCOPUS_INST_TOKEN`. New: `ORCID_CLIENT_ID`, `ORCID_CLIENT_SECRET`. No credential is written to JSON or HTML. OAuth client credentials use `/read-public`; missing credentials or authentication failure falls back to anonymous public reads, with a warning for failed authentication. Only public ORCID metadata is requested. Observe provider terms for display and reuse.

### Discovery

Scopus and optional WoS discovery remain. ORCID public works and OpenAlex works filtered by the owner's ORCID independently suggest new DOI records. New unindexed candidates require exact Crossref DOI, allowed bibliographic publication type, and a matching author ORCID or full normalized owner name. Unverified candidates are skipped; no Scopus/WoS index badge is inferred from ORCID/OpenAlex. Existing archive records remain untouched by this stricter candidate gate. DOI deduplication and DOI-only display remain. Crossref-unavailable works are not automatically imported. ORCID detailed works are checked for the same DOI and public contributor ORCIDs; refresh every 90 days.

### Collaborators

`collaborators.json` is generated from the DOI archive on manual/nightly publication refresh. Crossref byline order is retained. Exact same-paper ORCID/name matches link OpenAlex authorship identities; ORCID / OpenAlex IDs consolidate across papers. Conflicting ORCIDs are not merged. Unidentified authors stay unlinked and are listed in `unresolved` for review. No person search or inferred profile URLs based solely on name. v5.16 removes the public Collaborators section and navigation link. Matched byline names link to the recorded researcher profile or open a compact profile chooser when multiple links exist. Unmatched names remain plain text. The collaborator archive continues to synchronize unchanged. Affiliation labels are historical (from joint papers), not necessarily current employment. ORCID public researcher URLs and external identifiers provide additional personal/university, Scopus and WoS profile links when declared. OpenAlex identifiers are linked directly. Profiles are refreshed every 30 days; last valid profile data retained on request errors. The file is committed automatically but not copied to the Pages artifact; only rendered public details are deployed. The GitHub repository itself is public, so never enter private data.

Optional `collaborator_overrides.json` is created manually (not overwritten by automation). Example only (replace placeholders with actual keys from collaborators.json and verified URLs):

```json
{
  "researchers": {
    "openalex:A123456789": {
      "name": "Verified Researcher Name",
      "profiles": {"University": "https://example.edu/profile", "Website": "https://example.edu/research"}
    }
  },
  "matches": {
    "10.1234/example": {"1": "openalex:A123456789"}
  }
}
```

`matches` uses the normalized DOI and zero-based author position in the provider byline. Use only after verifying the identity; avoid positional overrides on records with unstable bylines. A profile URL set to null removes that labeled automatic profile. Only HTTPS URLs are shown. Keep this file separate from generated data.

### Header

Fixed navigation overlays the photographs with no background at the top, becomes solid theme-colored after 12px scroll; mobile/tablet (<=900px) uses a collapsed hamburger navigation with a separate theme button. Escape, outside click, and navigation links close it. The full-screen photo includes the header height. PlumX medium (64px) is retained. Photos use cover and may crop on unusual aspect ratios; no stretching. Existing publication layout, video-only Selected research, SDGs, citation tools, index filters, and GitHub repository exclusions are unchanged.

### Verification

Run `python -m unittest discover -s tests -v` and `python tools/build.py --stage`. 66 local automated tests passed, including 10 new mocked discovery, OAuth and identity tests. Local Chromium layout checked at 1440x900, 1024x768, 920x768, 768x1024, 390x844, 360x640, and 844x390 using photographs from the earlier supplied Pages artifact. Live provider credentials, API payload availability, and GitHub deployment are not verified locally. Inspect the first new manual run summary and `collaborators.json` unresolved entries. The preview uses the earlier local archive, not the latest live bibliography.

## v5.16 — Compact coauthor profile links

Replace `tools/build.py`, `tools/index.template.html`, and optionally add `tests/test_collaborator_display.py`. The publication archive, collaborator database, workflow, and API credentials are unchanged. Multiple recorded profile URLs open a native modal; one URL opens directly in a new tab. JavaScript-disabled visitors use the primary link. Missing or stale identity mappings do not produce guessed links. 70 automated tests passed. The dialog and publication filters were tested in Chromium with synthetic researcher records at desktop and mobile widths. Live collaborator profiles were not queried.
