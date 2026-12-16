import { Link } from "react-router-dom";

// Public home page for visitors who aren't signed in (signed-in users see a shortcut to their dashboard).
export default function Landing({ signedIn }) {
  return (
    <div className="landing">
      <header className="lp-header">
        <div className="lp-wrap lp-header-in">
          <Link to="/" className="lp-logo"><img src="/favicon.svg" alt="" width="30" height="30" />SiteLog</Link>
          <nav className="lp-nav" aria-label="Page">
            <a href="#how">How it works</a>
            <a href="#features">Features</a>
            <a href="#trust">Accuracy</a>
          </nav>
          <div className="row" style={{ gap: 8 }}>
            {signedIn ? <Link className="btn btn-primary" to="/app">Open dashboard</Link> : (
              <>
                <Link className="btn lp-btn-ghost" to="/login">Sign in</Link>
                <Link className="btn btn-primary" to="/signup">Get started</Link>
              </>
            )}
          </div>
        </div>
      </header>

      <section className="lp-hero">
        <div className="lp-wrap lp-hero-in">
          <div>
            <p className="lp-eyebrow">AI site reporting for construction companies</p>
            <h1>Know what happened on every site today, without driving there.</h1>
            <p className="lp-lead">
              Your foremen send a WhatsApp voice note, text or photo after work, in English, Swahili or Sheng.
              SiteLog turns it into progress, materials used, attendance and issues, and sends you one clear summary
              every evening.
            </p>
            <div className="row" style={{ gap: 10, marginTop: 26 }}>
              <Link className="btn btn-primary lp-btn-lg" to={signedIn ? "/app" : "/signup"}>
                {signedIn ? "Open dashboard" : "Create your account"}
              </Link>
              <a className="btn lp-btn-ghost lp-btn-lg" href="#how">See how it works</a>
            </div>
            <p className="lp-note">No app for your workers to install. They use the WhatsApp they already have.</p>
          </div>
          <PhoneDemo />
        </div>
      </section>

      <section className="lp-section lp-pains">
        <div className="lp-wrap lp-pain-grid">
          <Pain title="Site visits eat your day">Driving between sites to check progress leaves little time to run the business.</Pain>
          <Pain title="Phone calls get forgotten">"We're almost done" isn't a number you can plan with, and nobody writes it down.</Pain>
          <Pain title="Materials go missing">Without daily usage records, you find out about overuse when the cement has already run out.</Pain>
        </div>
      </section>

      <section className="lp-section" id="how">
        <div className="lp-wrap">
          <h2 className="lp-h2">How it works</h2>
          <p className="lp-sub">Set up in minutes. Your team keeps working the way they already do.</p>
          <ol className="lp-steps">
            <li>
              <span className="lp-step-n">1</span>
              <h3>Add your sites and foremen</h3>
              <p>Create an account, list your sites, and add the phone numbers of the people who report from them.</p>
            </li>
            <li>
              <span className="lp-step-n">2</span>
              <h3>They report on WhatsApp</h3>
              <p>A quick voice note, text or photo after work. SiteLog replies in their language with what it recorded, and asks when something is unclear.</p>
            </li>
            <li>
              <span className="lp-step-n">3</span>
              <h3>You see the whole picture</h3>
              <p>Every site's progress, materials, workforce and problems in one dashboard, plus a summary at 6pm.</p>
            </li>
          </ol>
        </div>
      </section>

      <section className="lp-section lp-alt" id="features">
        <div className="lp-wrap">
          <h2 className="lp-h2">Everything an owner needs to know, every day</h2>
          <div className="lp-features">
            <Feature icon="📋" title="Daily summary at 6pm">Each site's progress, work done, headcount, materials and problems in one message you can read in a minute.</Feature>
            <Feature icon="⚠️" title="Instant alerts">Safety incidents, material use running ahead of the budget, stages falling behind, and sites that haven't reported.</Feature>
            <Feature icon="🧱" title="Material budgets">See cement, sand, steel and more used against what you planned, for each site, before it becomes a loss.</Feature>
            <Feature icon="❓" title="Ask your sites">"How much cement has Kitengela used this month?" Ask in plain language and get an answer from your records.</Feature>
            <Feature icon="🎤" title="Speaks your team's language">Voice notes in English, Swahili or Sheng are transcribed and understood. Photos are described too.</Feature>
            <Feature icon="📈" title="Progress you can track">Stage-by-stage progress for each site, with a clear flag when a stage is past its planned date.</Feature>
          </div>
        </div>
      </section>

      <section className="lp-section" id="trust">
        <div className="lp-wrap lp-trust">
          <div>
            <h2 className="lp-h2" style={{ textAlign: "left" }}>Numbers you can rely on</h2>
            <ul className="lp-checks">
              <li><b>Totals come from your records, not from the AI.</b> The AI only reads each report. Every figure in a summary is calculated from what was recorded.</li>
              <li><b>Unsure reports wait for you.</b> When a message is unclear, it goes to a review queue instead of being trusted blindly.</li>
              <li><b>Workers see what was recorded.</b> Each report gets a reply listing what SiteLog understood, and a question back when something is missing.</li>
              <li><b>Site photos stay private.</b> Photos and voice notes are never public. Your dashboard opens them through links that expire after a few hours.</li>
            </ul>
          </div>
          <div className="lp-summary" aria-label="Example daily summary">
            <div className="lp-summary-head">📋 Example: your 6pm summary</div>
            <pre>{`🏗️ Kitengela Apartments — 52% overall
🔨 First floor walling
✅ Columns for staircase cast
👷 12 on site, 2 absent
🧱 Cement: used 45 bags
🔴 Concrete mixer broke down at 2pm

🏗️ Ruiru Maisonettes — 62% overall
👷 8 on site
🟠 Rain stopped work from 3pm
⏰ Behind schedule: Foundation

❗ No report from: Syokimau Warehouse`}</pre>
          </div>
        </div>
      </section>

      <section className="lp-cta">
        <div className="lp-wrap">
          <h2>Stop chasing updates. Start reading them.</h2>
          <p>Create an account, add your first site, and get your first report today.</p>
          <Link className="btn lp-btn-light lp-btn-lg" to={signedIn ? "/app" : "/signup"}>
            {signedIn ? "Open dashboard" : "Get started"}
          </Link>
        </div>
      </section>

      <footer className="lp-footer">
        <div className="lp-wrap row spread">
          <span className="row" style={{ gap: 8 }}><img src="/favicon.svg" alt="" width="22" height="22" />SiteLog</span>
          <span>© {new Date().getFullYear()} SiteLog · Built for construction teams in Kenya</span>
        </div>
      </footer>
    </div>
  );
}

function Pain({ title, children }) {
  return <div><h3>{title}</h3><p>{children}</p></div>;
}

function Feature({ icon, title, children }) {
  return (
    <div className="lp-feature">
      <span className="lp-feature-icon" aria-hidden="true">{icon}</span>
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}

// A WhatsApp-style conversation showing a foreman's report and SiteLog's confirmation.
function PhoneDemo() {
  return (
    <div className="lp-phone" role="img" aria-label="Example: a foreman sends a voice note on WhatsApp and SiteLog replies with what it recorded">
      <div className="lp-phone-top">
        <img src="/favicon.svg" alt="" width="26" height="26" />
        <div><b>SiteLog</b><span>Kitengela Apartments</span></div>
      </div>
      <div className="lp-chat">
        <div className="lp-msg lp-msg-in">
          <div className="lp-voice"><span>▶</span><i /><small>0:42</small></div>
          <div className="lp-transcript">"Leo tumemaliza walling ya first floor upande wa kaskazini. Tumetumia bags 45 za cement. Watu 12 walikuja, wawili hawakuja. Mixer imeharibika saa nane."</div>
          <time>5:12 pm</time>
        </div>
        <div className="lp-msg lp-msg-out">
          <b>Asante! Nimerekodi kwa Kitengela Apartments:</b>
          <ul>
            <li>🔨 Walling ya first floor, upande wa kaskazini</li>
            <li>🧱 Cement: bags 45 zimetumika</li>
            <li>👷 Watu 12 kazini, 2 hawakuja</li>
            <li>🔴 Mixer imeharibika saa nane</li>
          </ul>
          <time>5:12 pm</time>
        </div>
      </div>
    </div>
  );
}
