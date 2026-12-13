-- Prices and allowances are separate facts; unlimited or unreported limits remain NULL.
select * from {{ ref('subscription_plans') }} where plan_id <> '__sentinel__'
