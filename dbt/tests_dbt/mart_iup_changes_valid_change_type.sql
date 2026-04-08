select *
from {{ ref('mart_iup_changes') }}
where change_type not in ('new', 'updated', 'deleted')
