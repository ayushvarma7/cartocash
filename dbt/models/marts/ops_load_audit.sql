-- One row per file load attempt.
select load_id, source, period, file_name, status, rows_expected, rows_loaded, message,
    finished_at, seconds
from {{ source('raw', 'load_audit') }}
