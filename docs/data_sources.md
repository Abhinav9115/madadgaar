# Public legal material

The December 2026 starter file includes short English excerpts, page-level links and editorial summaries prepared from the passages displayed on India Code. It excludes full PDFs. A retrieval date is not a commencement date. The links below identify the source documents. Exact pages are also available through each citation.

- [Constitution of India · Article 14 · page 25](https://www.indiacode.nic.in/bitstream/123456789/16124/1/the_constitution_of_india.pdf?fm=pdf#page=25)
- [Constitution of India · Article 21 · page 28](https://www.indiacode.nic.in/bitstream/123456789/16124/1/the_constitution_of_india.pdf?fm=pdf#page=28)
- [Constitution of India · Article 21A · page 28](https://www.indiacode.nic.in/bitstream/123456789/16124/1/the_constitution_of_india.pdf?fm=pdf#page=28)
- [Right to Information Act, 2005 · Section 3 · page 4](https://www.indiacode.nic.in/bitstream/123456789/6926/1/the_right_to_information_act%2C_2005.pdf#page=4)
- [Right to Information Act, 2005 · Section 6(2) · page 9](https://upload.indiacode.nic.in/showfile?actid=AC_CEN_26_36_00004_200522_1517807322955&filename=a2005-22.pdf&type=actfile#page=9)
- [Consumer Protection Act, 2019 · Section 2(9)(ii) · page 3](https://www.indiacode.nic.in/bitstream/123456789/12808/1/the_consumer_protection_act%2C_2019_no._35_of_2019_date_09.08.2019.pdf#page=3)
- [Bharatiya Nagarik Suraksha Sanhita, 2023 · Section 47(1) · page 31](https://www.indiacode.nic.in/bitstream/123456789/20340/1/bnss%2C_2023.pdf#page=31)
- [Bharatiya Nagarik Suraksha Sanhita, 2023 · Section 173(1) · page 67](https://www.indiacode.nic.in/bitstream/123456789/20340/1/bnss%2C_2023.pdf#page=67)
- [Bharatiya Nyaya Sanhita, 2023 · Section 303(1) · page 155](https://www.indiacode.nic.in/bitstream/123456789/21069/1/bns__iiitmanipur_english%2Bmanipuri_compressed.pdf#page=155)
- [Information Technology Act, 2000 · Section 66C · page 24](https://www.indiacode.nic.in/bitstream/123456789/13116/1/it_act_2000_updated.pdf#page=24)
- [Indian Contract Act, 1872 · Section 10 · page 13](https://www.indiacode.nic.in/bitstream/123456789/2187/2/A187209.pdf#page=13)

The indexed text contains short fragments. Read the full provision, provisos, exceptions and subsequent amendments before relying on it. No entries are certified as currently applicable or binding. The core refuses dated or State-specific legal conclusions when the facts cannot be verified. Index dates filter inclusive intervals supplied on import. For State filters the library also shows national material.

## Offline import

Work on public files only. Never copy a private contract or client matter into the public pipeline. The builder takes a complete set of inputs, creates a separate temporary SQLite database, checks it, and atomically replaces the selected output on success. It adds the starter set every time. **Choose a new index filename** to keep the old collection intact. Stop the app before switching databases. Set MADAD_INDEX to the absolute path of the new file before restarting.

```text
python -m ingestion.pipeline --index data/review.sqlite --pdf data/raw/document.pdf data/raw/document.json
python -m ingestion.pipeline --index data/review.sqlite --export data/imported.jsonl
python -m ingestion.pipeline --index data/next.sqlite --jsonl data/imported.jsonl --jsonl data/new.jsonl
```

Supply a metadata JSON file next to the PDF. Replace the example version and retrieval date with the values for your copy.

```json
{
  "title": "Constitution of India",
  "kind": "Constitution",
  "jurisdiction": "India",
  "version": "local-reference-copy",
  "retrieved": "2026-12-19",
  "url": "https://www.indiacode.nic.in/bitstream/123456789/16124/1/the_constitution_of_india.pdf?fm=pdf"
}
```

Use kind Judgment for case material. Provide court, decision_date and citation if established, with the case name as title. For structured records use one UTF-8 JSON object per line. The PDF metadata above plus unique id, ref and quote are required. Other supported fields include tags, topic, page, effective_from and effective_until. Leave unknown dates empty. Only HTTPS URLs on the supported official domains are accepted. This allow-list alone does not prove authenticity. The importer marks all added records unreviewed. An imported answer cannot approve itself. To expand the answer set, verify the original, all translations and current scope, review the new bundled data and checksum in source control, and add regression cases.

PDF extraction uses page and heading heuristics. Scan-only pages, complex multilingual layouts and broken headings require manual correction or separate local OCR. Pages with almost no text are skipped. Review the resulting chunks manually, especially cross-page exceptions. Additional sources stay in the library until reviewed. The library limits the visible result set, so use a specific search for large imports.

## Optional online stage

Shell DNS access to India Code was unavailable in the build workspace. Official excerpts were checked using public search. The direct PDF downloader was not exercised online. Some sites may decline automated access.

Use only after checking source terms. The opt-in command below builds and runs the importer in its own container with only the public raw-data directory mounted. It reads no app credentials, chats or microphone buffers. It uses the fixed PDF links in the registry, checks robots, rate-limits requests, caps file sizes, records digests and skips completed archives. Failed downloads are listed in failed.json. A rerun retries failures. There is no captcha handling or authentication bypass.

```text
docker compose --profile public run --rm --build public-import --allow-public-download
```

If access is unavailable, manually obtain an authorised public copy and use the offline builder. Keep the raw documents alongside their metadata so you can inspect the full originals offline. The app displays cached passages and does not serve arbitrary raw files.
