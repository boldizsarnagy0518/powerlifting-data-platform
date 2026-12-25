# Decisions

Short notes on the choices that shape this project. Each one lists what was rejected and why.

## 1. Feasibility: the question can be answered, with coarser groups than first planned

Measured on release `2026-12-19-ff7206c5` (4,100,791 rows). The rule was: at least 100,000 usable
second-to-third attempt pairs per lift, and most groups with at least 200 attempts.

| Lift | Usable pairs |
|---|---|
| Squat | 1,228,044 |
| Bench press | 1,739,933 |
| Deadlift | 1,318,759 |

The first design had 9 jump sizes and 6 equipment types. Only 37% of its most detailed groups reached
200 attempts, so it **failed** the rule. The final design has 6 jump sizes after a made second, 3 after a
missed second, and 4 equipment types. Now 1,162 of 1,721 groups (68%) reach 200, and they hold 99.1% of
the attempts at that level. Two dbt tests repeat this check on every build.

*Rejected:* a lower limit than 200 (intervals wider than about ±7 points), and hiding groups without
changing the design (most filter combinations would have been empty).

## 2. Duplicate lifts count once

A lifter who enters two divisions at one meet has two rows with the same lifts. That is 339,111 lifts, or
3.5%. Lifts with the same lifter, meet, lift and first three attempts are counted once. Listings that cannot
be used are left out first. From the rest, the one with the least supportive equipment is kept. This is
our own assumption and not a rule of OpenPowerlifting.

*Rejected:* removing only fully identical rows (this leaves most duplicates in), and keeping one row per
lifter and meet (this would lose real second entries with different attempts), and keeping the first line in
the file (the result would change when the file is sorted in another way).

## 3. All levels of the filters are calculated in dbt

The page lets people choose "All" for sex, weight class and equipment. Small groups are hidden, so the page
could not add up the visible groups to get a correct "All". `int_third_attempt_groups` uses
`grouping sets` to calculate each level from the attempts.

*Rejected:* sending single attempts to the browser. It would be slow and would publish row-level data.

## 4. Wilson interval

A 95% Wilson score interval works for small samples and for rates near 0% or 100%, and it is one formula.

*Rejected:* the simple normal interval (it can go below 0% or above 100%) and a bootstrap by lifter. The
bootstrap would respect that the same lifters appear many times, but it is slow and harder to explain.

`checks/clustered_errors.py` shows what this costs. It computes the standard error of all 1,961 published groups
again, with the attempts of one lifter as one cluster. In the release of 19 December 2026 it was 2.4% larger in the
median group and 17.5% larger at most (men's 66 kg class, single-ply deadlift after a made second, >7.5 to 10 kg).

## 5. Matching results between two releases

The file has no stable ID. The matching key is: name, date, federation, meet country, meet name, event,
equipment and division. Of 4,100,791 rows, 25,389 (0.6%) share their key with another row.

`mart_release_comparison` first matches identical results under the same key. What is left under a key is
paired up as "changed", and the rest is "added" or "removed".

Where it can fail:

- A corrected name, meet name, date, division or equipment looks like one removed and one added result.
  This also happens when a lifter gets a number, such as "#1", because of a namesake.
- Under a shared key, a removed result and an unrelated new one would be counted as one change.
- Meet town and state are not part of the key. They did not make any more rows unique.

Age, country, state and points are ignored. They describe the lifter or are derived, so one fix can touch
many old rows.

Only one real release was available when this was built. The comparison is tested with invented lifters in
`tests/test_pipeline.py`, and the page says that there is nothing to compare yet.

## 6. Keyed hashes instead of names between releases

GitHub's servers start empty every week, so something from the last release has to be stored, and
artifacts of a public repository can be downloaded. The stored file has two HMAC-SHA256 values per
result, cut to 64 bits, and nothing else. The key is a repository secret.

*Rejected:* a plain hash (names are public, so anyone can hash all of them and compare), storing the last
release itself (it has names), and GitHub's cache (entries are removed after 7 days without use, which is
too close to a weekly schedule).

The stored files are kept for 20 days. That survives one failed weekly run and keeps at most three of them, about
390 MB. *Rejected:* 90 days, which would grow to about 1.7 GB. GitHub Free includes 500 MB, and its documentation
does not say clearly whether public repositories count.

If the key is lost or changed, the comparison has to start again. `fingerprint.py` stops with a clear
message instead of reporting 4 million changes.

## 7. The last good version is protected in three places

1. `ingest.py` replaces the current file only after the zip, columns, types, dates and row count passed.
2. `export.py` replaces the page data only when a full `dbt build` had no failed or skipped step and every
   test in dbt's manifest really ran.
3. The workflow publishes only when the whole build job passed.

`release_log.csv` lists only releases that got through. New releases are compared with its last line: they
may not be older, and the export stops when the number of rows or usable pairs, the success rate of one of the six
largest groups or the number of lifts left out for any reason moved too much. The limits are in
`pipeline/release_check.py`. The busiest week since 2023 used about a quarter of the limits for growth and for the
exclusion reasons, and a sixth of the limit for rates. Only one real release was available, so the weekly changes were
rebuilt from the meet dates. They leave out old meets that are added later. If a strong change is real, `new_baseline`
in the workflow accepts it.

The log also names our counting rules. Numbers that were counted with other rules are not compared: the export stops
and asks for one run with `new_baseline`. That run adds a line with the new rules, even when the file is the same. So a
change of our own never looks like a change in the source. The page of 23 December 2026 was built with rules 1. Rules 2
moved 1,304 of its 1,962 groups, most of them by a few attempts. The comparison of two files is not affected, because
the fingerprints are made from the raw file.

Impossible attempts, such as 0 kg, have a fixed limit of 50 per kind. `new_baseline` does not switch that off, and it
does not switch off any check of the file or any dbt test.

## 8. A hand-written page instead of Evidence

Version 1 used the older npm version of Evidence, because the new one needs a server and GitHub Pages can only
serve files. It worked, but it looked like every other dashboard. It also needed Node, a build step and
hundreds of packages, and it loaded a database into the browser to show a few numbers.

Now `site/` holds plain HTML, CSS and JavaScript. `export.py` writes three small JSON files (the main one is
about 30 kB compressed), and only when every dbt test passed. The page makes no request to another site.

The price is that nobody else tests this code. So `checks/page_check.py` opens the finished page in a browser,
goes through all 570 filter combinations, and compares every number with the marts in DuckDB. It does not read
the JSON files, so it also finds mistakes in the export. The weekly workflow does not publish if it finds one.

*Rejected:* keeping Evidence with its own styles (the main view would still be a chart component), and a
framework such as Svelte (a build step for a few pages).

### Why a wall of lights

Referees show a white light for a good lift and a red one for a miss. The page shows 100 lights for each jump
size, so a rate becomes something to count.

- The lights are filled in order from the bottom. People misjudge scattered icons
  ([Xiong et al., 2022](https://groups.cs.umass.edu/hci-vis/wp-content/uploads/sites/33/2022/11/Investigating-Perceptual-Biases-in-Icon-Arrays.pdf)).
- Misses are red and also smaller, so the colour is not the only sign.
- The page opens on the most common jump in the group and not on the one with the highest rate.
- After a change of lift or filter, lines on the wall mark the previous choice.
- A label is the usual jump of its group, such as "5 kg", and a note says that the few jumps in between are counted
  there too. Only the page uses these labels (`site/jumps.js`). The data keeps the exact names, so older releases still
  work. *Rejected:* ">2.5–5", which is exact but slow to read. The table still shows the limits.

*Rejected after working sketches:* loaded bars placed at the height of their success rate (it reads as an
ordinary dot chart, and the height can be mistaken for lifting height), and a fan from the second attempt to
each jump, as thick as its number of attempts (slow to read, and the main result was not the first thing seen).

### Below the wall: the same 100 lights tell a story

The wall compares jump sizes. It hides what happens after a miss behind a filter. So the part below it follows 100
lifts from the second attempt to the third, for everybody, one lift at a time. The lights move when the reader
scrolls, and the page scrolls as usual. With reduced motion they change without moving.

- In the release of 19 December 2026, thirds after a miss were good more often with up to 5 kg more than with the
  same weight. This is easy to read as advice. So the next step keeps the same lights on and says that the file does
  not say why, and that this is not a reason to add weight. A test keeps these sentences in place.
- Headlines are built from the data and make no claim about which number is higher. They were also checked with
  invented numbers that turn the result around.
- If one group is too small to show, the story for that lift is hidden, because it would not be about everybody.

The data quality page starts with the same wall for the years since 2000, because missing attempts are its main
limit. A visitor can choose a federation. A white light always means that something is there, and an empty ring that
it is missing. The release changes were a page with one paragraph, so they are now a part of this page. The old
address still leads to them.

*Rejected after a working prototype:* the wall turned to weight classes (a good tool, but the same picture again below
the first one).

## 9. Versions

dbt Core 1.12.8, dbt-duckdb 1.12.0 and DuckDB 2.0.1 on Python 3.12. The dbt-duckdb 1.12.0 package itself
names DuckDB 2.0.1 in one of its extras, and the full build passed with it. dbt v2 is not used.

## 10. Keeping the schedule alive

GitHub turns off schedules in public repositories after 60 days without activity. After each new release
the workflow commits one line to `release_log.csv`. That is useful as a history and counts as activity.

*Rejected:* empty commits, or calling the GitHub API to switch the workflow on again. Both exist only to
get around the rule.

If OpenPowerlifting stops publishing, there are no commits. The alert about a missing release comes long
before the 60 days are over.
