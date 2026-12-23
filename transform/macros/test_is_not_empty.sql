{# Generic test: other tests look for bad rows, so an empty table passes all of them. #}
{% test is_not_empty(model) %}

select 'no rows' as problem
where not exists (select 1 from {{ model }})

{% endtest %}
