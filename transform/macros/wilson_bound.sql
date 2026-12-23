{#
    One end of the 95% Wilson score interval for a success rate.
    side is '-' for the lower end and '+' for the upper end.
    Formula: https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval
    The exact interval lies between 0 and 1 and contains the rate. The limits remove the rounding
    errors in the last digit, which can break both.
#}
{% macro wilson_bound(successes, attempts, side) %}
{%- set z = 1.96 -%}
{%- set bound -%}
(
    ({{ successes }} + {{ z }} * {{ z }} / 2)
    {{ side }} {{ z }} * sqrt(
        {{ successes }} * ({{ attempts }} - {{ successes }}) / {{ attempts }}
        + {{ z }} * {{ z }} / 4
    )
) / ({{ attempts }} + {{ z }} * {{ z }})
{%- endset -%}
{%- if side == '-' -%}
greatest(0, least({{ successes }} / {{ attempts }}, {{ bound }}))
{%- else -%}
least(1, greatest({{ successes }} / {{ attempts }}, {{ bound }}))
{%- endif -%}
{% endmacro %}
