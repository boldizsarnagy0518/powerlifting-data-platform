{#
    One end of the 95% Wilson score interval for a success rate.
    side is '-' for the lower end and '+' for the upper end.
    Formula: https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval
#}
{% macro wilson_bound(successes, attempts, side) %}
{%- set z = 1.96 -%}
(
    ({{ successes }} + {{ z }} * {{ z }} / 2)
    {{ side }} {{ z }} * sqrt(
        {{ successes }} * ({{ attempts }} - {{ successes }}) / {{ attempts }}
        + {{ z }} * {{ z }} / 4
    )
) / ({{ attempts }} + {{ z }} * {{ z }})
{% endmacro %}
