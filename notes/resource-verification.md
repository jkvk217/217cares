# Community Resources: how listings are checked and updated

The `/resources` page is generated from the files in `data/resources/`. Nobody edits
individual cards in the page. One data change updates the page, the directory search,
and the service worker cache after a normal build and deploy.

## Where the data lives

| File | What it holds |
| --- | --- |
| `data/resources/meta.json` | Page wording, report email, area ZIP lists |
| `data/resources/categories.json` | The 25 categories (English and Spanish names) |
| `data/resources/emergency.json` | Emergency phone lines at the top of the page |
| `data/resources/phrases.json` | Plain-language search phrases ("I'm homeless", "I need rehab") |
| `data/resources/sangamon/*.json` | Local Springfield / Sangamon County listings |
| `data/resources/statewide/*.json` | Illinois-wide listings |
| `data/resources/national/*.json` | Nationwide listings |
| `data/resources.json` | Generated file the website reads. Do not edit by hand. |

To add a new area later, make a new folder under `data/resources/` (for example
`data/resources/champaign/`), add its ZIP list to `areas` in `meta.json`, and add the
folder name to `SCOPES` in `tools/build_resources.py`. No page rewrite is needed.

## Adding or editing a listing

1. Open the right region file and add one object to the list, or edit an existing one.
2. Use an existing listing as the pattern. Required fields: `id`, `name`, `categories`,
   `description`, `descriptionEs`, `scope`, `zipsKey`, `cost`, `emergency`, `methods`,
   `sourceUrl`, `verified`.
3. Write a short description in your own words. Do not copy the provider's text.
4. Leave out anything you cannot confirm. Do not guess. A blank field, or `null`, shows
   as "Contact provider for details" on the page.
5. Set `"verified"` to the date you checked the source (YYYY-MM-DD).
6. Run:
   ```
   py -3 tools/build_resources.py
   py -3 tools/build.py
   ```
   The first command stops on duplicate IDs or names, unknown categories, bad fields,
   or a phrase that points at a missing resource.
7. Check the page locally, then open a pull request. A second volunteer compares the
   changed listings with their source URLs before merge.

Duplicate rule: one entry per organization service. Use the same `id` and add extra
categories to the same entry instead of making a second card for the same service.

## Verification schedule

- Every listing shows its own `verified` date on the card.
- Re-check listings each quarter, and sooner if a visitor reports a change.
- Priority order for re-checks: crisis lines, shelter and housing, rent/utility help,
  health clinics, then the rest.
- Always re-check phone numbers and hours. Those change most often.
- When a listing cannot be checked, keep it if the source page still exists, and change
  the `verified` date only after the check.

## Visitor reports and volunteer changes

- Every card has a **Report incorrect information** button. The report goes to
  217cares@gmail.com through the same form as pantry reports.
- No visitor submission is published automatically. A maintainer checks the source and
  edits the data file. Only then does the change go live.
- Keep the report form free of personal details. Ask only for what is wrong with the
  listing and an optional reply email.

## Rules for listings

- Only public services from official provider or government sources. News articles,
  directories, and 211 listings can point to a source, but the source URL in the data
  should be the official page whenever one exists.
- Do not claim an organization is affiliated with, endorses, or partners with Illinois Help Network.
- Illinois Help Network is a directory. It does not give emergency help, health care, or legal
  advice, and the page says so.
- No paid APIs and no live scraping at page load. Research happens by hand when data is
  updated; the page reads one static JSON file.
