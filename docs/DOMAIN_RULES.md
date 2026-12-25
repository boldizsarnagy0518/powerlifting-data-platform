# Powerlifting rules used in this project

Each rule says what the code does and why. For the eight rules marked **Confirmed**, another choice is also
reasonable. They are a coach's decision and not a fact from the data. The coach who directs this project accepted
all eight on 23 December 2026.

Sources: the [OpenPowerlifting column descriptions](https://openpowerlifting.gitlab.io/opl-csv/bulk-csv-docs.html)
and the [IPF Technical Rules Book, version of 1 March 2026](https://www.irishpowerliftingfederation.com/wp-content/uploads/2026/03/2026-IPF-Technical-Rulebook-effective-01-March-2026-v3.pdf).
Other federations have their own rules, so the IPF book explains the data but does not cover all of it.

## Facts from the sources

| Fact | Source |
|---|---|
| A negative attempt is a missed lift. The number is the weight on the bar. | OpenPowerlifting |
| Not every federation reports attempts. Some publish only the best lift. | OpenPowerlifting |
| A fourth attempt is for a record and never counts toward the total. | OpenPowerlifting |
| Equipment is the category entered, not what the lifter wore. | OpenPowerlifting |
| `DQ` is any disqualification, `DD` is a failed drug test, `NS` is a no-show, `G` is a guest lifter. | OpenPowerlifting |
| An empty `Sanctioned` value means "Yes". | OpenPowerlifting |
| Attempts go up by at least 2.5 kg, except for records. | IPF, Order of competition, 4 |
| With no weight submitted in time, a made lift goes up by 2.5 kg and a missed lift is repeated. | IPF, Order of competition, (j) |
| Three misses in one lift remove the lifter from the total, but they may still do the other lifts. | IPF, Order of competition, 6 |
| A bodyweight of exactly 52.0 kg is in the 52 kg class, 52.01 kg is in the next one. | IPF, 1.2 |

## What counts as a usable third attempt

A lift is used when the second and third attempts are both known. It is left out for these reasons, checked in
this order in `transform/models/intermediate/int_attempt_checks.sql`:

1. **Zero-weight attempt.** Nobody attempts 0 kg, so this is a data error. The release of
   19 December 2026 has none.
2. **No attempts reported.** Only the best lift is known, so there is no jump to measure.
3. **Second or third attempt missing.** This includes lifters who passed the third attempt. The file cannot tell
   a pass from a missing number.
4. **Doping disqualification (`DD`).** The result was cancelled. **Confirmed 1**
5. **Unsanctioned meet.** OpenPowerlifting does not use these for rankings or records either. **Confirmed 2**
6. **Third lighter than second.** Not allowed in competition, so this is a data error (19 lifts).
7. **No increase after a made second.** Also not allowed, so a data error (7 lifts).
8. **Same lifts listed twice.** Usually a lifter who entered two divisions. The lifts happened once, so one listing
   counts. This is checked last, so a listing that is left out for another reason never replaces a good one.

When the listings name different equipment, the least supportive one counts: Raw, Wraps, Single-ply, Multi-ply, and
then the two rare categories. **This is our own assumption, not a rule of OpenPowerlifting.** The file does not say what
the lifter wore. We assume that a lift listed as raw was done raw, because support is not allowed there. If only the
bodyweight differs, the lowest one counts, which is also our choice. The order of the lines in the file never matters.

**Other disqualified lifters (`DQ`) stay in.** Most of them missed all attempts at one lift. Without them the
success rates would look too good, above all after a missed second. **Confirmed 3**

**Guest lifters (`G`) stay in.** Their lifts are judged like all others.

These are rules 2. The first published page used rules 1: the first listing in the file counted, before any other reason
was checked, and there was no rule for 0 kg. Every line of `release_log.csv` names its rules.

## Jump size

- Jump = weight of the third attempt minus weight of the second, both without the sign.
- After a missed second, the jump is measured from the weight that was missed. Zero means a repeat.
- Jumps are in kilograms and not in percent of the second attempt. **Confirmed 4**
- Jump sizes include their upper limit: "5 kg" on the page is more than 2.5 and up to 5 kg, and "12.5–15 kg" is more
  than 10 and up to 15 kg. After a miss, "2.5 or 5 kg more" is more than 0 and up to 5 kg. The limits are in
  `transform/seeds/jump_bins.csv`, where the group names still spell them out. **Confirmed 5**
- The labels name the usual jump. In the release of 19 December 2026, after a made second, 96.4%, 96.3%, 94.1% and 95.9%
  of the jumps in the first four groups are exactly 2.5, 5, 7.5 and 10 kg. In the fifth, 94.9% are 12.5 to 15 kg. After
  a miss, 94.8% of the small increases are exactly 2.5 or 5 kg. The others can come from pound meets (10 lb is about
  4.5 kg) or record attempts. The file does not mark either.
- After a made second there are six sizes. After a missed second there are three, because few lifters add
  weight after a miss.
- A jump of 2.5 kg can also mean that nobody submitted a weight in time. The data cannot show this.

## Filters

- **Weight class:** the IPF classes, worked out from bodyweight for every federation and year. Federations use
  many class systems (for example 82.5 and 83 kg), and separate groups for each would be too small. The junior
  classes (53 kg men, 43 kg women) are part of the lightest class. **Confirmed 6**
- **Equipment:** Raw, Wraps, Single-ply and Multi-ply. Unlimited and Straps are too rare for their own filter
  (together 12,298 usable lifts) and count only under "All".
- **Wraps on bench and deadlift:** knee wraps should not matter for these lifts, but the category is kept as
  reported and not joined with Raw. **Confirmed 7**
- **Sex:** M and F. The Mx category is too small for a filter and counts only under "All".
- **All events together:** a bench press in a bench-only meet counts like one in a full meet, although the lifter
  has not squatted before it. **Confirmed 8**

## What must never be claimed

The success rate of a jump size is not the effect of that jump size. Lifters choose the jump after the second
attempt, when they know how hard it was. An easy second leads to a big jump and also to a better chance on the
third. The data has no measure of how hard the second attempt was, so the two cannot be separated.
