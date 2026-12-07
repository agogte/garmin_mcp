<script lang="ts">
  import { Spring } from "../lib/spring.svelte";

  interface Props {
    /** 0..1+ of the limit. */
    value: number;
    status: "good" | "soon" | "retire" | "unknown";
    label: string;
  }

  let { value, status, label }: Props = $props();

  const fill = new Spring(0, { response: 0.6, damping: 0.86, precision: 0.0005 });
  $effect(() => {
    fill.set(Math.min(1, Math.max(0, value)));
  });
</script>

<div
  class="meter {status}"
  role="meter"
  aria-label={label}
  aria-valuemin="0"
  aria-valuemax="100"
  aria-valuenow={Math.round(value * 100)}
>
  <div class="fill" style:transform="scaleX({fill.current})"></div>
</div>

<style>
  .meter {
    height: 8px;
    border-radius: var(--r-pill);
    background: var(--s1-track);
    overflow: hidden;
  }
  .fill {
    height: 100%;
    border-radius: inherit;
    background: var(--s1);
    transform-origin: left center;
  }
  .soon .fill {
    background: var(--warn);
  }
  .soon {
    background: color-mix(in srgb, var(--warn) 22%, transparent);
  }
  .retire .fill {
    background: var(--critical);
  }
  .retire {
    background: color-mix(in srgb, var(--critical) 22%, transparent);
  }
</style>
