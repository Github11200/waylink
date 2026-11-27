<script lang="ts">
  import { Button } from '#lib/components/ui/button/index.js';
  import Copy from '@lucide/svelte/icons/copy';
  import Check from '@lucide/svelte/icons/check';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import Network from '@lucide/svelte/icons/network';
  import { onMount } from 'svelte';

  const commands = {
    unix: 'curl -fsSL https://raw.githubusercontent.com/Github11200/instagraph/main/install.sh | bash',
    windows: 'irm https://raw.githubusercontent.com/Github11200/instagraph/main/install.ps1 | iex'
  };
  let platform = $state<'unix' | 'windows'>('unix');
  let command = $derived(commands[platform]);
  let copied = $state(false);
  let copyError = $state(false);
  let demoVideo: HTMLVideoElement;
  onMount(() => {
    if (/Windows/i.test(navigator.userAgent)) platform = 'windows';
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      void demoVideo.play().catch(() => {});
    }
  });
  async function copyCommand() {
    try {
      await navigator.clipboard.writeText(command);
      copied = true;
      copyError = false;
      setTimeout(() => copied = false, 2500);
    } catch { copyError = true; }
  }
</script>

<svelte:head>
  <title>Instagraph — A map of the people you know</title>
  <meta name="description" content="Explore your Instagram and LinkedIn connections as an interactive map, running on your own computer." />
  <meta property="og:title" content="Instagraph — A map of the people you know" />
  <meta property="og:description" content="Explore the connections between people with Instagraph." />
  <meta name="theme-color" content="#fafaf7" />
</svelte:head>

<a class="skip" href="#main">Skip to content</a>
<header class="site-header wrap">
  <a class="wordmark" href="#top" aria-label="Instagraph home"><Network class="wordmark-icon" aria-hidden="true" /> instagraph</a>
  <nav aria-label="Main navigation"><a href="#how-it-works">How it works</a><a href="https://github.com/Github11200/instagraph" target="_blank" rel="noreferrer">GitHub <ArrowUpRight /></a></nav>
  <Button href="#get-started" class="pill-button">Get Instagraph <ArrowUpRight data-icon="inline-end" /></Button>
</header>
<main id="main">
  <section class="landing-hero" id="top">
    <div class="hero-inner wrap">
      <h1>Google Maps for<br /><span>your connections.</span></h1>
      <p class="lead">Find paths between people and explore your first, second, and third-degree connections on Instagram and LinkedIn.</p>
      <div class="hero-actions"><Button onclick={copyCommand} class="pill-button hero-button">{#if copied}<Check data-icon="inline-start" /> Copied command{:else}<Copy data-icon="inline-start" /> Copy install command{/if}</Button><a href="#how-it-works" class="quiet-link">See how it works <span aria-hidden="true">↓</span></a></div>
      {#if copyError}<p class="hero-requirement" role="status">Could not copy automatically. Copy the command below instead.</p>{/if}
      <div class="product-window" aria-label="Instagraph app demonstration with fictional data">
        <video bind:this={demoVideo} muted loop playsinline preload="metadata" poster="/instagraph-demo-poster.webp" aria-label="Instagraph app demonstration"><source src="/instagraph-demo.webm" type="video/webm" />Your browser does not support video.</video>
      </div>
    </div>
  </section>
  <section class="how-section" id="how-it-works"><div class="wrap how-inner">
    <div class="how-heading"><h2>Find your way<br /><span>through your network.</span></h2><p>See the connections available to your account and discover the routes between people.</p></div>
    <div class="steps"><article><span>01</span><h3>Map your network</h3><p>Explore your first, second, third-degree connections and beyond.</p></article><article><span>02</span><h3>Find a route</h3><p>Choose two people and discover a path through your mapped connections.</p></article><article><span>03</span><h3>Explore locally</h3><p>Your graph and login sessions stay on your computer.</p></article></div>
  </div></section>
  <section class="setup-section" id="get-started"><div class="wrap setup-inner"><h2>Start exploring<br /><span>your connections.</span></h2><p>Run Instagraph on your computer with one command.</p><div class="platform-picker" aria-label="Choose your operating system"><Button variant="ghost" aria-pressed={platform === 'unix'} onclick={() => { platform = 'unix'; copied = false; }}>macOS / Linux</Button><Button variant="ghost" aria-pressed={platform === 'windows'} onclick={() => { platform = 'windows'; copied = false; }}>Windows</Button></div><div class="command-box"><code>{command}</code><Button onclick={copyCommand} class="command-copy">{#if copied}<Check data-icon="inline-start" /> Copied{:else}<Copy data-icon="inline-start" /> Copy{/if}</Button></div><p class="setup-note"><a href={platform === 'windows' ? 'https://github.com/Github11200/instagraph/blob/main/install.ps1' : 'https://github.com/Github11200/instagraph/blob/main/install.sh'}>Review the installer</a></p></div></section>
</main>
<footer class="site-footer wrap"><a class="wordmark" href="#top"><Network class="wordmark-icon" aria-hidden="true" /> instagraph</a><a href="https://github.com/Github11200/instagraph">GitHub ↗</a></footer>
