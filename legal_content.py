"""Body text for the legal / trust pages (required by AdSense, Monetag, etc.). Edit freely."""


def legal_pages(site, url, email):
    updated = ""
    privacy = f"""
<p>{updated} This policy explains what information {site} ({url}) collects and how it is used.</p>
<h2>Information we collect</h2>
<p>{site} does not require an account and does not ask you to submit personal information. Searches, the IBAN
validator and the code lookup tools run in your browser; the values you type are not sent to our servers.</p>
<p>Like most websites, our hosting provider (Cloudflare) may process technical data such as your IP address,
browser type and requested pages in server logs and for security and performance purposes.</p>
<h2>Cookies and advertising</h2>
<p>We use third-party advertising partners to display ads. These partners, including Google, may use cookies,
web beacons and similar technologies to serve ads based on your visits to this and other websites.
Google's use of advertising cookies enables it and its partners to serve ads based on your visit to {site}
and/or other sites on the Internet. You can opt out of personalised advertising at
<a href="https://adssettings.google.com" rel="noopener nofollow">adssettings.google.com</a> or at
<a href="https://www.aboutads.info" rel="noopener nofollow">aboutads.info</a>.</p>
<p>Where required by law (for example in the EEA, UK and Switzerland), ads are only personalised after you give
consent through the consent banner provided by our advertising partner.</p>
<h2>Your rights</h2>
<p>Depending on where you live (GDPR, UK GDPR, CCPA/CPRA and similar laws) you may have the right to access,
correct or delete personal data held about you, and to object to its processing. Because we do not operate
user accounts, most such requests concern our advertising partners; you can also contact us at
<a href="mailto:{email}">{email}</a>.</p>
<h2>Children</h2><p>{site} is not directed to children under 13 and does not knowingly collect their data.</p>
<h2>Changes</h2><p>We may update this policy from time to time. Changes take effect when published on this page.</p>
"""
    terms = f"""
<p>By using {site} you agree to these terms. If you do not agree, please do not use the site.</p>
<h2>Use of the site</h2>
<p>{site} provides reference information free of charge. You may use it for personal or business reference.
You may not scrape the site in a way that degrades its performance, attempt to disrupt it, or misrepresent
its content as official.</p>
<h2>No warranty</h2>
<p>The site and its data are provided "as is" and "as available" without warranties of any kind. We do not
guarantee that the information is complete, accurate or current.</p>
<h2>Limitation of liability</h2>
<p>To the maximum extent permitted by law, {site} and its operators are not liable for any loss arising from
the use of, or reliance on, information on this site, including losses from misdirected payments, customs
declarations or classification decisions.</p>
<h2>Third-party links and ads</h2>
<p>The site may contain advertisements and links to third-party sites. We are not responsible for their
content or practices.</p>
<h2>Intellectual property</h2>
<p>Underlying open datasets remain subject to their own licences. Site design and original text are
&copy; {site}.</p>
<h2>Contact</h2><p><a href="mailto:{email}">{email}</a></p>
"""
    disclaimer = f"""
<p><strong>{site} is an informational reference, not official guidance.</strong></p>
<h2>Customs and tariff codes</h2>
<p>Harmonized System (HS) codes are standardised to six digits by the World Customs Organization. National
tariff schedules (for example HTS, TARIC or CN) add further digits, duty rates and rules that differ per
country and change over time. Always confirm classification and duty with the customs authority of the
importing country or a licensed customs broker.</p>
<h2>Bank, SWIFT/BIC and routing codes</h2>
<p>Bank identifiers change when banks merge, close or reassign codes. Entries on this site may be incomplete or
outdated. <strong>Always confirm payment details directly with the recipient's bank before sending money.</strong>
{site} accepts no responsibility for payments sent using information from this site.</p>
<h2>Exchange rates</h2>
<p>Rates shown are reference rates published by the European Central Bank, distributed via the Frankfurter API.
They are indicative only and are not the rates at which you can buy or sell currency.</p>
<h2>IBAN validator</h2>
<p>The validator only checks the format and check digits (ISO 13616 / MOD-97). A valid result does not mean the
account exists or belongs to a particular person.</p>
<h2>Not professional advice</h2>
<p>Nothing on this site is legal, financial, tax or customs advice.</p>
"""
    about = f"""
<p>{site} is a free reference site that makes three kinds of public information easy to look up: Harmonized
System tariff codes, bank identifier codes (SWIFT/BIC and routing numbers) and daily reference exchange rates.</p>
<h2>Where the data comes from</h2>
<ul>
<li><strong>HS codes:</strong> the open "Harmonized System" dataset published by the Datahub community on GitHub.</li>
<li><strong>Exchange rates:</strong> European Central Bank reference rates via the Frankfurter API.</li>
<li><strong>Bank codes:</strong> open bank-code datasets, normalised and validated (routing numbers are checked
with the ABA checksum, SWIFT/BIC codes with the ISO 9362 format).</li>
</ul>
<h2>How it is updated</h2>
<p>The whole site is rebuilt automatically every day, so exchange rates and the latest published datasets are
reflected without manual editing.</p>
<h2>Found a mistake?</h2>
<p>Please <a href="/contact">tell us</a>. Corrections are welcome.</p>
"""
    contact = f"""
<p>Questions, corrections or removal requests? Email us at <a href="mailto:{email}">{email}</a>.</p>
<p>When reporting a wrong bank code or HS description, please include the page URL and the correct value
with a source if possible. We aim to reply within a few business days.</p>
"""
    return {
        "privacy": ("Privacy Policy", f"Privacy policy for {site}: data we collect, cookies and advertising.", privacy),
        "terms": ("Terms of Use", f"Terms of use for {site}.", terms),
        "disclaimer": ("Disclaimer", f"Disclaimer for {site}: information is for reference only.", disclaimer),
        "about": ("About", f"About {site}: free HS codes, bank codes and exchange rates reference.", about),
        "contact": ("Contact", f"Contact {site}.", contact),
    }
