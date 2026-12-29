{{ config(tags=['web']) }}
select * from {{ ref('mart_funnel_daily') }} where strict_sessions > loose_sessions
