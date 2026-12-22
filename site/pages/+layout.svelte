<script>
	import '@evidence-dev/tailwind/fonts.css';
	import '../app.css';
	import { EvidenceDefaultLayout } from '@evidence-dev/core-components';
	export let data;
</script>

<EvidenceDefaultLayout {data} title="Third Attempts" homePageName="Success by jump size" hideBreadcrumbs>
	<slot slot="content" />
</EvidenceDefaultLayout>
