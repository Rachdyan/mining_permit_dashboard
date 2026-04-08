with ranked as (
    select
        *,
        row_number() over (
            partition by snapshot_date, license_key
            order by fetched_at_utc desc, run_id desc
        ) as snapshot_rank
    from {{ ref('stg_iup_features') }}
)

select
    *
from ranked
where snapshot_rank = 1
