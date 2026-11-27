<section class="features" id="features" aria-labelledby="features-heading">
  <div class="inner">
    <div class="intro">
      <p class="eyebrow"><span></span> A clearer view of your network</p>
      <h2 id="features-heading">People are connected.<br /><em>See how.</em></h2>
      <p class="intro-copy">Instagraph turns the connections you can access on Instagram and LinkedIn into a map you can explore, one person at a time.</p>
    </div>

    <div class="story">
      <div class="map" aria-label="Illustration of people connected in a network" role="img">
        <div class="map-top"><span>YOUR NETWORK</span><span class="map-dot">● &nbsp; MAP VIEW</span></div>
        <svg viewBox="0 0 600 340" aria-hidden="true">
          <g class="edges">
            <path d="M290 164 L145 91 M290 164 L188 264 M290 164 L410 83 M290 164 L457 214 M290 164 L341 276 M145 91 L76 168 M145 91 L188 264 M410 83 L510 115 M410 83 L457 214 M457 214 L510 115 M457 214 L341 276" />
            <path class="secondary" d="M76 168 L188 264 M510 115 L556 192 M341 276 L457 214" />
          </g>
          <g class="nodes">
            <circle cx="76" cy="168" r="6" /><circle cx="145" cy="91" r="10" />
            <circle cx="188" cy="264" r="8" /><circle cx="410" cy="83" r="9" />
            <circle cx="510" cy="115" r="6" /><circle cx="556" cy="192" r="5" />
            <circle cx="457" cy="214" r="11" /><circle cx="341" cy="276" r="7" />
            <circle class="halo" cx="290" cy="164" r="29" /><circle class="center" cx="290" cy="164" r="13" />
          </g>
        </svg>
        <div class="map-bottom"><span><i></i> YOU</span><span>CONNECTIONS, IN CONTEXT</span></div>
      </div>

      <div class="story-copy">
        <p class="index">01 / THE MAP</p>
        <h3>From a list of names to a bigger picture.</h3>
        <p>Start with a profile and watch your network take shape. Explore individual connections, reveal groups, and follow the threads between people.</p>
      </div>
    </div>

    <div class="details">
      <article>
        <p class="index">02 / FIND A PATH</p>
        <h3>See the connections between you.</h3>
        <p>Choose two people to find a route through the connections already in your map. Search deeper when you want to explore further.</p>
      </article>
      <article>
        <p class="index">03 / KEEP IT LOCAL</p>
        <h3>Your map, on your machine.</h3>
        <p>Instagraph runs locally and saves your graph and login sessions on your computer. Instagram and LinkedIn data are kept separate.</p>
      </article>
      <article>
        <p class="index">04 / EXPLORE AT YOUR PACE</p>
        <h3>Go where curiosity takes you.</h3>
        <p>Expand a person’s available connections, filter the view, or export your graph to JSON. What you can see depends on the platform and your account.</p>
      </article>
    </div>
  </div>
</section>

<style>
  .features { background: #f5f5f0; color: #202b27; padding: 120px 28px 112px; font-family: inherit; }
  .inner { max-width: 1200px; margin: 0 auto; }
  .intro { display: grid; grid-template-columns: 1fr 1fr; column-gap: 40px; align-items: end; margin-bottom: 68px; }
  .eyebrow, .index { font-size: 11px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; }
  .eyebrow { grid-column: 1 / -1; color: #63736b; margin: 0 0 24px; }
  .eyebrow span { display: inline-block; width: 7px; height: 7px; margin-right: 8px; border-radius: 50%; background: #8cb69a; vertical-align: 1px; }
  h2, h3, p { margin: 0; }
  h2 { font-size: clamp(42px, 5.6vw, 76px); line-height: 1.03; letter-spacing: -.055em; font-weight: 500; }
  h2 em { color: #82998a; font-style: normal; }
  .intro-copy { max-width: 390px; justify-self: end; color: #63716a; font-size: 17px; line-height: 1.65; }
  .story { display: grid; grid-template-columns: 1.45fr 1fr; background: #e8ede7; min-height: 390px; }
  .map { position: relative; min-width: 0; overflow: hidden; background: #dce8dc; padding: 26px; display: flex; flex-direction: column; justify-content: space-between; }
  .map-top, .map-bottom { display: flex; justify-content: space-between; gap: 12px; color: #687f70; font-size: 9px; font-weight: 700; letter-spacing: .12em; }
  .map-dot { color: #779783; }
  .map svg { width: 100%; max-height: 300px; }
  .edges { fill: none; stroke: #a7bfae; stroke-width: 1.2; }
  .edges .secondary { stroke-dasharray: 4 5; }
  .nodes { fill: #92ad99; stroke: #dce8dc; stroke-width: 3; }
  .nodes .halo { fill: #c3d9c6; stroke: none; }
  .nodes .center { fill: #365d47; stroke: #f2f6ee; stroke-width: 4; }
  .map-bottom i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #365d47; margin-right: 5px; }
  .story-copy { display: flex; flex-direction: column; justify-content: center; padding: 52px clamp(32px, 5vw, 72px); }
  .index { color: #71877a; margin-bottom: 24px; }
  h3 { font-size: 25px; line-height: 1.2; letter-spacing: -.035em; font-weight: 500; }
  .story-copy h3 { max-width: 340px; font-size: clamp(29px, 3vw, 40px); }
  .story-copy > p:last-child, .details article > p:last-child { color: #66766c; font-size: 15px; line-height: 1.7; margin-top: 20px; }
  .details { display: grid; grid-template-columns: repeat(3, 1fr); gap: 48px; margin-top: 70px; }
  .details article { border-top: 1px solid #ccd5cc; padding-top: 24px; }
  .details h3 { max-width: 280px; }
  @media (max-width: 760px) {
    .features { padding: 80px 22px; }
    .intro { grid-template-columns: 1fr; gap: 22px; margin-bottom: 40px; }
    .eyebrow { margin-bottom: 0; }
    .intro-copy { justify-self: start; }
    .story { grid-template-columns: 1fr; }
    .map { min-height: 280px; padding: 22px; }
    .story-copy { padding: 42px 28px 48px; }
    .details { grid-template-columns: 1fr; gap: 32px; margin-top: 48px; }
  }
</style>
