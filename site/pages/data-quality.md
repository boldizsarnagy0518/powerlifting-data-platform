---
title: Data quality
description: Which federations report attempts, what is missing and which checks passed.
sidebar_position: 2
---

What the results on this site are built from, and what is missing.

## Which lifts are used

Each result has up to three lifts. A lift is used when the second and third attempts are both known.
A lift that fits more than one reason is counted under the first one that applies.

```sql exclusions
select
    status,
    sum(lifts) as lifts,
    sum(lifts) / sum(sum(lifts)) over () as share
from opl.exclusions
group by status
order by status = 'usable' desc, lifts desc
```

<DataTable data={exclusions} rows=all sortable=false downloadable=false>
    <Column id=status title="Status" wrap=true />
    <Column id=lifts title="Lifts" fmt=num0 />
    <Column id=share title="Share" fmt=pct2 />
</DataTable>

"Same lifts listed twice" is mostly lifters who entered two divisions at one meet. Their lifts happened
once, so they count once.

```sql group_sizes
select
    sum(shown_groups) as shown_groups,
    sum(all_groups) as all_groups,
    sum(shown_attempts) / sum(all_attempts) as shown_share
from opl.group_sizes
```

At the most detailed filter level, <Value data={group_sizes} column=shown_groups fmt=num0/> of
<Value data={group_sizes} column=all_groups fmt=num0/> groups have at least 200 third attempts and are
shown. They hold <Value data={group_sizes} column=shown_share fmt=pct1/> of the attempts at that level.

## Who reports attempts, by year

```sql coverage_by_year
select
    meet_year,
    sum(lifts_with_attempts) / sum(lifts) as coverage
from opl.attempt_coverage
where meet_year >= 2000
group by meet_year
order by meet_year
```

Share of lifts with at least one reported attempt, all federations together, since 2000.

<LineChart
    data={coverage_by_year}
    x=meet_year
    y=coverage
    yFmt=pct0
    xFmt="0"
    yMin=0
    yMax=1
    colorPalette={['#2370cd']}
/>

## Who reports attempts, by federation

```sql coverage_years
select meet_year::varchar as meet_year
from opl.attempt_coverage
group by meet_year
order by meet_year desc
```

<Dropdown name=year title="Year" data={coverage_years} value=meet_year order="meet_year desc" defaultValue="All">
    <DropdownOption value="All" valueLabel="All years" />
</Dropdown>

```sql coverage_by_federation
select
    federation,
    sum(lifts) as lifts,
    sum(lifts_with_attempts) as lifts_with_attempts,
    sum(lifts_with_attempts) / sum(lifts) as coverage
from opl.attempt_coverage
where '${inputs.year.value}' = 'All' or meet_year::varchar = '${inputs.year.value}'
group by federation
order by lifts desc
```

<DataTable data={coverage_by_federation} rows=15 search=true downloadable=false>
    <Column id=federation title="Federation" />
    <Column id=lifts title="Lifts" fmt=num0 />
    <Column id=lifts_with_attempts title="With attempts" fmt=num0 />
    <Column id=coverage title="Coverage" fmt=pct0 />
</DataTable>

## Missing values

```sql missing_values
select
    column_name,
    missing_rows,
    missing_share
from opl.missing_values
order by missing_share desc
```

Share of result rows where a column is empty. An empty total is normal when a lifter was disqualified.

<DataTable data={missing_values} rows=all sortable=false downloadable=false>
    <Column id=column_name title="Column" />
    <Column id=missing_rows title="Empty rows" fmt=num0 />
    <Column id=missing_share title="Share" fmt=pct1 />
</DataTable>

## Checks

```sql dbt_tests
select
    test_name,
    test_type,
    status
from opl.dbt_tests
order by test_type desc, test_name
```

```sql test_count
select
    count(*) as tests,
    count(*) filter (where status = 'pass') as passed
from opl.dbt_tests
```

<Value data={test_count} column=passed/> of <Value data={test_count} column=tests/> automatic checks
passed for this release. A new release is published only when every check passes.

<DataTable data={dbt_tests} rows=10 search=true downloadable=false>
    <Column id=test_name title="Check" wrap=true />
    <Column id=test_type title="Type" />
    <Column id=status title="Result" />
</DataTable>
