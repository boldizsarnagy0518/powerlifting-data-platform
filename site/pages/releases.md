---
title: Release changes
description: Results added, changed and removed since the previous OpenPowerlifting release.
sidebar_position: 3
---

```sql comparison
select * from opl.release_comparison
```

OpenPowerlifting publishes a new file every week. This site uses the <Value data={comparison} column=release_date fmt="mmmm d, yyyy"/>
release. It has revision <Value data={comparison} column=revision/> and <Value data={comparison} column=row_count fmt=num0/> results.

{#if comparison[0].previous_release_id}

Compared with release <Value data={comparison} column=previous_release_id/>:

```sql changes
select 1 as position, 'Added' as change, added as results from opl.release_comparison
union all
select 2, 'Changed', changed from opl.release_comparison
union all
select 3, 'Removed', removed from opl.release_comparison
union all
select 4, 'Unchanged', unchanged from opl.release_comparison
order by position
```

<DataTable data={changes} rows=all sortable=false downloadable=false>
    <Column id=change title="Change" />
    <Column id=results title="Results" fmt=num0 />
</DataTable>

{:else}

**This is the first release tracked here, so there is nothing to compare it with yet.** The counts of
added, changed and removed results will appear after the next release.

{/if}

## How results are matched

The file has no stable ID for a result. We match on lifter, meet date, federation, country, meet name,
event, equipment and division together. That has limits:

- If a name, a meet or a division is corrected, the result counts as one removed and one added.
- Some results share their key with another result: <Value data={comparison} column=results_sharing_a_key fmt=num0/> in
  this release. Their totals are right, but a change may be paired with the wrong one of them.
- "Changed" means the result itself: bodyweight, class, attempts, total or place. Changes to age,
  country or points are ignored.
