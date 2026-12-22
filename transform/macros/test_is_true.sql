{# Generic test: fails for every row where the given condition is not true. #}
{% test is_true(model, condition) %}

select *
from {{ model }}
where ({{ condition }}) is not true

{% endtest %}
