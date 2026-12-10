select * from unnest([
    struct(0 as payment_key, 'Flex Fare' as payment_method),
    struct(1, 'Credit card'),
    struct(2, 'Cash'),
    struct(3, 'No charge'),
    struct(4, 'Dispute'),
    struct(5, 'Unknown'),
    struct(6, 'Voided trip'),
    struct(-1, 'Missing or unmapped')
])
