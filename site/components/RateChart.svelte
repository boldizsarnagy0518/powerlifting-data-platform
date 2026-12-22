<!--
  Success rate per jump size: a dot for the rate and a vertical line for the 95% interval.
  Expects rows with jump_bin, attempts, success_rate, ci_low and ci_high, in display order.
-->
<script>
	import { ECharts } from '@evidence-dev/core-components';

	export let data;

	const BLUE = '#2370cd';
	const TEXT = '#666666';
	const GRID = '#e5e5e5';

	const percent = (value) => `${(value * 100).toFixed(1)}%`;

	// ECharts has no built-in error bar, so this draws one line per jump size.
	function drawInterval(params, api) {
		const [x, top] = api.coord([api.value(0), api.value(2)]);
		const bottom = api.coord([api.value(0), api.value(1)])[1];
		return {
			type: 'line',
			shape: { x1: x, x2: x, y1: top, y2: bottom },
			style: { stroke: BLUE, lineWidth: 2, opacity: 0.6 }
		};
	}

	function describe(params) {
		const row = rows[params[0].dataIndex];
		return (
			`<b>${row.jump_bin}</b><br>` +
			`Good lifts: ${percent(row.success_rate)}<br>` +
			`95% interval: ${percent(row.ci_low)} to ${percent(row.ci_high)}<br>` +
			`Third attempts: ${Number(row.attempts).toLocaleString('en-US')}`
		);
	}

	$: rows = Array.from(data ?? []);

	$: config = {
		animation: false,
		grid: { left: 8, right: 8, top: 16, bottom: 8, containLabel: true },
		tooltip: { trigger: 'axis', formatter: describe, confine: true },
		xAxis: {
			type: 'category',
			data: rows.map((row) => row.jump_bin),
			axisTick: { show: false },
			axisLine: { lineStyle: { color: GRID } },
			// Six labels must fit side by side on a phone; three have more room.
			axisLabel: { color: TEXT, interval: 0, fontSize: 11, width: rows.length > 3 ? 40 : 90, overflow: 'break' }
		},
		yAxis: {
			type: 'value',
			min: 0,
			max: 1,
			interval: 0.25,
			axisLabel: { color: TEXT, formatter: (value) => `${value * 100}%` },
			splitLine: { lineStyle: { color: GRID } }
		},
		series: [
			{
				type: 'custom',
				renderItem: drawInterval,
				encode: { x: 0, y: [1, 2] },
				data: rows.map((row, index) => [index, row.ci_low, row.ci_high])
			},
			{
				type: 'scatter',
				symbolSize: 11,
				itemStyle: { color: BLUE, borderColor: '#ffffff', borderWidth: 2 },
				data: rows.map((row) => row.success_rate)
			}
		]
	};
</script>

{#if rows.length > 0}
	<ECharts {config} height="300px" />
{:else if data?.dataLoaded}
	<p class="my-6 text-sm">
		Every jump size in this group has fewer than 200 third attempts, so nothing is shown.
	</p>
{/if}
