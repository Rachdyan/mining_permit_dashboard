with snapshot_bounds as (
    select
        min(snapshot_date) as first_snapshot_date,
        count(distinct snapshot_date) as snapshot_count
    from {{ ref('int_iup_daily_snapshot') }}
),
daily as (
    select
        *,
        lag(record_hash) over (partition by license_key order by snapshot_date) as prev_record_hash,
        lag(attribute_hash) over (partition by license_key order by snapshot_date) as prev_attribute_hash,
        lag(geometry_hash) over (partition by license_key order by snapshot_date) as prev_geometry_hash,
        lag(snapshot_date) over (partition by license_key order by snapshot_date) as prev_snapshot_date
    from {{ ref('int_iup_daily_snapshot') }}
),
change_events as (
    select
        run_id,
        snapshot_date,
        fetched_at_utc,
        license_key,
        nama_usaha,
        kegiatan,
        kode_wiup,
        source_objectid,
        case
            when prev_snapshot_date is null
             and snapshot_date > snapshot_bounds.first_snapshot_date then 'new'
            when prev_record_hash <> record_hash then 'updated'
            else null
        end as change_type,
        coalesce(prev_attribute_hash <> attribute_hash, false) as attribute_changed,
        coalesce(prev_geometry_hash <> geometry_hash, false) as geometry_changed
    from daily
    cross join snapshot_bounds
),
deletions as (
    select
        prev.run_id,
        curr.snapshot_date,
        curr.fetched_at_utc,
        prev.license_key,
        prev.nama_usaha,
        prev.kegiatan,
        prev.kode_wiup,
        prev.source_objectid,
        'deleted' as change_type,
        false as attribute_changed,
        false as geometry_changed
    from {{ ref('int_iup_daily_snapshot') }} prev
    join (
        select
            snapshot_date,
            max(fetched_at_utc) as fetched_at_utc
        from {{ ref('int_iup_daily_snapshot') }}
        group by 1
    ) curr
      on curr.snapshot_date > prev.snapshot_date
    where not exists (
        select 1
        from {{ ref('int_iup_daily_snapshot') }} nxt
        where nxt.snapshot_date = curr.snapshot_date
          and nxt.license_key = prev.license_key
    )
      and curr.snapshot_date = (
        select min(next_snapshot.snapshot_date)
        from {{ ref('int_iup_daily_snapshot') }} next_snapshot
        where next_snapshot.snapshot_date > prev.snapshot_date
    )
)

select change_events.*
from change_events
cross join snapshot_bounds
where change_type is not null
  and snapshot_bounds.snapshot_count > 1

union all

select *
from deletions
