select * from unnest([
    struct(0 as rate_code_key, 'Missing or unmapped' as rate_code_name),
    struct(1, 'Standard'),
    struct(2, 'JFK'),
    struct(3, 'Newark'),
    struct(4, 'Nassau or Westchester'),
    struct(5, 'Negotiated'),
    struct(6, 'Group ride'),
    struct(99, 'Null or unknown')
])
