select * from unnest([
    struct(0 as vendor_key, 'Unknown or other' as vendor_name),
    struct(1, 'Creative Mobile Technologies'),
    struct(2, 'Curb Mobility'),
    struct(6, 'Myle Technologies'),
    struct(7, 'Helix')
])
