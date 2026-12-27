"""英語のプライバシーポリシーと利用規約。運営者の本名・住所は載せない（個人運営のため）。"""
from __future__ import annotations

UPDATED = "2026-12-28"

PRIVACY = f"""<div class='prose'>
<p class='muted'>Last updated: {UPDATED}</p>
<p class='lead'>Japan Ownership Ledger is a small, independently run publication based in Japan. This policy explains what personal data we collect, why, and what you can do about it.</p>

<h2>What we collect</h2>
<ul>
<li><b>Your email address</b>, when you subscribe to the weekly digest or join a waitlist (for example the company-check report).</li>
<li><b>Sign-up context</b>: which page or form you used (for example “home” or “company-check waitlist”). We use this to understand which pages are useful.</li>
<li><b>Email engagement data</b> that our newsletter provider may record, such as whether an email was delivered or opened and which links were clicked.</li>
<li><b>Anything you send us</b>, for example when you reply to an email or use the question form on this site. With a question we also receive the page you asked from. Sending one subscribes you to the weekly digest, as the form says.</li>
</ul>
<p>We do not ask for your name, company or payment details, and we do not buy or sell personal data.</p>

<h2>How we use it</h2>
<ul>
<li>To send you the emails you signed up for: the weekly digest and, if you joined a waitlist, a notice when that product launches.</li>
<li>To answer your messages and correct errors you report. If we publish your question with our answer, we leave out your name and email address.</li>
<li>To see, in aggregate, which pages and emails are useful, so we can improve them.</li>
</ul>
<p>We process this data on the basis of your consent (you subscribe yourself and can withdraw at any time) and our legitimate interest in running and improving the publication.</p>

<h2>Service providers</h2>
<ul>
<li><b>Buttondown</b> (United States) stores the subscriber list and sends our emails. <a href='https://buttondown.com/legal/privacy' rel='nofollow noopener'>Buttondown privacy policy</a>.</li>
<li><b>GitHub Pages</b> (GitHub, Inc., United States) hosts this website and may log visitors' IP addresses for security. <a href='https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement' rel='nofollow noopener'>GitHub privacy statement</a>.</li>
</ul>
<p>Because these providers are in the United States, your data is transferred outside Japan and, if you are in the EU/UK, outside the EEA/UK. By subscribing you consent to this transfer. These providers process data under their own published safeguards.</p>

<h2>Cookies and tracking on this website</h2>
<p>This website does not set its own cookies and does not use advertising. If you press “Follow” on a company or investor, that list and the date of your last visit are saved in your own browser's local storage so the front page can show what is new. They are never sent to us, and you can remove them at any time by clearing this site's data in your browser.</p>
<!--ANALYTICS-->

<h2>How long we keep it</h2>
<p>We keep your email address while you are subscribed. When you unsubscribe, you stop receiving emails; you can also ask us to delete your data completely.</p>

<h2>Your choices and rights</h2>
<ul>
<li><b>Unsubscribe</b> at any time with the link at the bottom of every email.</li>
<li><b>Access, correct or delete</b> your data, or object to its use, by replying to any of our emails. Depending on where you live (for example under the GDPR or Japan's Act on the Protection of Personal Information) you may also have the right to complain to your data protection authority.</li>
</ul>

<h2>Children</h2>
<p>This publication is intended for adults and professionals. We do not knowingly collect data from children.</p>

<h2>Changes</h2>
<p>If we change this policy, we will update the date above. Material changes will be announced in the weekly digest.</p>
</div>"""

TERMS = f"""<div class='prose'>
<p class='muted'>Last updated: {UPDATED}</p>
<p class='lead'>These terms apply to the Japan Ownership Ledger website and email digest (the “Service”). By using the Service you agree to them.</p>

<h2>1. What the Service is</h2>
<p>The Service publishes factual English summaries of large shareholding reports filed with the Financial Services Agency of Japan on EDINET. It is currently free.</p>

<h2>2. Not investment advice</h2>
<p>The Service provides general factual information only. It does not provide investment, legal, tax or other professional advice, does not recommend or rate any security,
does not consider anyone's individual circumstances and does not answer individual investment questions. Every reader receives the same content.
Nothing in the Service is an offer or solicitation to buy or sell any security. You are solely responsible for your own decisions.</p>

<h2>3. Accuracy</h2>
<p>Summaries are produced automatically from public filings. Names and purposes are translated by fixed rules and figures are taken as filed, so errors and omissions can occur.
Always check the original filing (linked from every row) before relying on any information. The Service is provided “as is”, without warranties of any kind.</p>

<h2>4. Limitation of liability</h2>
<p>To the fullest extent permitted by law, Japan Ownership Ledger is not liable for any loss or damage arising from the use of, or inability to use, the Service or any information in it,
including investment losses. Where liability cannot be excluded, it is limited to the amount you paid for the Service (zero for free use).</p>

<h2>5. Data source and licence</h2>
<p>Source: EDINET, operated by the Financial Services Agency of Japan, used under the
<a href='https://www.digital.go.jp/resources/open_data/public_data_license_v1.0' rel='nofollow noopener'>Public Data License 1.0</a>.
The content has been translated, summarised and edited by Japan Ownership Ledger; it is not the original government data, and the Financial Services Agency is not responsible for it.</p>

<h2>6. Your use of the content</h2>
<p>You may read the Service, forward individual emails and quote short excerpts with a link to the source. Do not republish the Service in bulk, resell it, or present it as your own.
The underlying government data remains available under its own licence.</p>

<h2>7. Subscriptions</h2>
<p>You may unsubscribe at any time. We may change, suspend or end the Service, or remove a subscriber who abuses it, at any time.
If paid features are introduced later, their prices and terms will be shown before you pay; nothing is charged without your explicit purchase.</p>

<h2>8. Privacy</h2>
<p>How we handle your email address is described in our <a href='privacy.html'>Privacy Policy</a>.</p>

<h2>9. Governing law</h2>
<p>These terms are governed by the laws of Japan. Mandatory consumer protection rules of your country of residence still apply where required.</p>

<h2>10. Changes and contact</h2>
<p>We may update these terms; the date above shows the latest version. Questions: reply to any digest email.</p>
</div>"""


ANALYTICS_ON = ("<p>We use Cloudflare Web Analytics (Cloudflare, Inc., United States) to count page views. It does not use cookies or "
                "fingerprinting and does not track you across websites. "
                "<a href='https://www.cloudflare.com/web-analytics/' rel='nofollow noopener'>About Cloudflare Web Analytics</a>.</p>")
ANALYTICS_OFF = "<p>We do not use third-party analytics scripts.</p>"


def privacy(analytics: bool) -> str:
    return PRIVACY.replace("<!--ANALYTICS-->", ANALYTICS_ON if analytics else ANALYTICS_OFF)
