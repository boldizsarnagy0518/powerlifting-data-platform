---
title: "Third Attempts: how big a jump pays off?"
description: Third-attempt success rates by jump size, from public OpenPowerlifting results.
sidebar_position: 1
---

```sql release
select release_date
from opl.release_comparison
```

```sql usable
select sum(lifts) as pairs
from opl.exclusions
where status = 'usable'
```

In a powerlifting meet, every lifter gets three attempts at each lift. After the second, the lifter
picks the weight for the last one. This page shows how often that third attempt was a good lift,
depending on how much weight was added.

The data is the <Value data={release} column=release_date fmt="mmmm d, yyyy"/> release of
OpenPowerlifting, with <Value data={usable} column=pairs fmt=num0/> usable third attempts.

**These numbers do not show that a jump size causes success.** Lifters choose the jump after they
feel how the second attempt moved. A big jump often follows an easy second, and a small one often
follows a hard second.

## Choose a group

<ButtonGroup name=lift title="Lift">
    <ButtonGroupItem valueLabel="Squat" value="squat" default />
    <ButtonGroupItem valueLabel="Bench press" value="bench" />
    <ButtonGroupItem valueLabel="Deadlift" value="deadlift" />
</ButtonGroup>

<ButtonGroup name=sex title="Sex">
    <ButtonGroupItem valueLabel="All" value="All" default />
    <ButtonGroupItem valueLabel="Men" value="M" />
    <ButtonGroupItem valueLabel="Women" value="F" />
</ButtonGroup>

```sql weight_classes
select
    sex,
    weight_class,
    class_order,
    if(weight_class = 'All', 'All', weight_class || ' kg') as label
from opl.third_attempt_success
where sex != 'All'
group by all
order by sex, class_order
```

<!-- Two menus, because Evidence would keep a men's class selected after a switch to women. -->

{#if inputs.sex === 'M'}

<Dropdown
    name=mens_class
    title="Weight class"
    data={weight_classes}
    where="sex = 'M'"
    value=weight_class
    label=label
    order=class_order
    defaultValue="All"
/>

{:else if inputs.sex === 'F'}

<Dropdown
    name=womens_class
    title="Weight class"
    data={weight_classes}
    where="sex = 'F'"
    value=weight_class
    label=label
    order=class_order
    defaultValue="All"
/>

{/if}

<Dropdown name=equipment title="Equipment" defaultValue="All">
    <DropdownOption value="All" valueLabel="All" />
    <DropdownOption value="Raw" valueLabel="Raw" />
    <DropdownOption value="Wraps" valueLabel="Raw with knee wraps" />
    <DropdownOption value="Single-ply" valueLabel="Single-ply" />
    <DropdownOption value="Multi-ply" valueLabel="Multi-ply" />
</Dropdown>

{#if inputs.sex === 'All'}

Choose men or women to filter by weight class.

{/if}

```sql selected
select
    *,
    printf('%.1f–%.1f%%', ci_low * 100, ci_high * 100) as interval_95
from opl.third_attempt_success
where lift = '${inputs.lift}'
    and sex = '${inputs.sex}'
    and weight_class = '${
        inputs.sex === 'M' ? inputs.mens_class.value
        : inputs.sex === 'F' ? inputs.womens_class.value
        : 'All'
    }'
    and equipment = '${inputs.equipment.value}'
order by bin_order
```

```sql after_made
select * from ${selected} where second_attempt = 'made' order by bin_order
```

```sql after_missed
select * from ${selected} where second_attempt = 'missed' order by bin_order
```

## After a made second attempt

Share of third attempts that were good lifts, by weight added. The vertical line is the 95% interval.

<RateChart data={after_made} />

<DataTable data={after_made} rows=all sortable=false downloadable=false compact=true>
    <Column id=jump_bin title="Weight added" />
    <Column id=attempts title="Attempts" fmt=num0 />
    <Column id=success_rate title="Good" fmt=pct1 />
    <Column id=interval_95 title="95% interval" align=right />
</DataTable>

## After a missed second attempt

Most lifters repeat the weight they missed. The few who add weight are a different group: some of them
may have missed the second on a technical fault and not on strength.

<RateChart data={after_missed} />

<DataTable data={after_missed} rows=all sortable=false downloadable=false compact=true>
    <Column id=jump_bin title="Weight added" />
    <Column id=attempts title="Attempts" fmt=num0 />
    <Column id=success_rate title="Good" fmt=pct1 />
    <Column id=interval_95 title="95% interval" align=right />
</DataTable>

## What these numbers cannot tell you

- **Not advice for one lifter.** The rates describe past groups. They do not say what would have
  happened with a different jump.
- **The second attempt matters, and we cannot see it.** The data says made or missed, not how hard the
  lift was.
- **Jumps are in kilograms.** Adding 10 kg is a small step for a 300 kg squat and a large one for a
  60 kg bench. Compare groups with care, above all when sex or weight class is set to "All".
- **Not every meet is here.** Many federations publish only the best lift. The
  [data quality page](data-quality) shows which ones report attempts.
- **The interval covers chance only.** It treats every attempt as independent, but the same lifters
  appear many times. In two groups we checked, the real uncertainty was 2% and 10% larger.
- **Small groups are hidden.** A jump size needs at least 200 third attempts to be shown.
- **Skipped third attempts are not counted.** Lifters who pass their last attempt are not in the rate.

Weight classes are the current IPF classes, worked out from bodyweight, so that all federations can be
compared. The class a lifter entered may have been different.

---

This page uses data from the OpenPowerlifting project, <https://www.openpowerlifting.org>. You may
download a copy of the data at <https://gitlab.com/openpowerlifting/opl-data>. This is an independent
project and is not run by OpenPowerlifting.
