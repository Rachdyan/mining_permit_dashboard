with ranked as (
    select
        *,
        row_number() over (
            partition by license_key
            order by snapshot_date desc, fetched_at_utc desc, run_id desc
        ) as current_rank
    from {{ ref('int_iup_daily_snapshot') }}
),
current as (
    select *
    from ranked
    where current_rank = 1
)

select
    *,
    (
        tgl_akhir_date is not null
        and tgl_akhir_date >= current_date
    ) as is_active
from current
