"""Version 1.0 of the Terms of Service and Privacy Policy.

Markup: '## ' heading, '- ' bullet, blank line between paragraphs, **bold**.
Placeholders {{CONTACT_EMAIL}} and {{OPERATOR_NAME}} are filled in when a page is served.
These texts describe what the application actually does. They are a starting point and
should be reviewed by a qualified lawyer for the places where the service is offered.
"""

TERMS_V1 = """
## 1. About DEVICE LINK and these Terms

DEVICE LINK is a web platform, operated by {{OPERATOR_NAME}} ("we", "us"), that lets parents, guardians and device owners view information that an Android device shares with a central dashboard. It has a public website, a dashboard for each account holder, a private page for each connected device, and a companion Android app that is installed on the supervised phone.

By creating an account, or by continuing to use DEVICE LINK after you have been asked to accept these Terms, you agree to them. If you do not agree, do not use the service.

## 2. Eligibility and registration

- You must be at least 18 years old, or the age of majority where you live, to create an account.
- You must give accurate registration details (full name and a working email address) and keep them up to date.
- You choose an account type when you register: "Parent / Guardian" or "Individual user". Choosing a type does not give you any right to monitor a device you are not authorised to supervise (see section 5).
- One person may not create accounts in order to avoid a suspension or a limit.

## 3. Account security and your responsibility

- Keep your password confidential and choose one that is strong and not used elsewhere.
- You are responsible for activity that happens through your account until you tell us otherwise. Tell us promptly if you think someone else has accessed it.
- Pairing codes are one-time secrets. Do not share them, post them or give them to anyone who is not the intended device user.
- You can change your password and log out of the dashboard at any time. We may suspend an account that appears to be compromised.

## 4. What the service does

DEVICE LINK shows you information that a paired Android phone chooses to share: basic device information, battery, storage and network status, and, only if the person using the phone switches them on, app usage, call log details, SMS details, notification details and location. A live screen view is possible only during a session that the person using the phone approves on the phone. The Privacy Policy lists exactly what is collected.

## 5. Device ownership and authorisation

You may connect a device only if one of the following is true:

- you own the device and you are the person who uses it;
- you are the parent or legal guardian of the child who uses it; or
- the adult who uses it has been told what DEVICE LINK collects and has freely agreed to the installation.

Before a pairing code is created, you must confirm that you have this authority. You must not install DEVICE LINK on, or pair, a device that belongs to someone else without that person's knowledge and agreement.

## 6. Consent is required, and it is separate from these Terms

- Accepting these Terms and the Privacy Policy is not consent to monitor any device, and it is not consent to any optional feature.
- A phone connects only when someone enters a pairing code in the DEVICE LINK app on that phone. The app is meant to explain what is collected and to let the person using the phone choose which optional features to switch on.
- Our servers store optional data (app usage, calls, SMS, notifications, location, screen sharing) only while the phone reports that the feature is switched on and you have not switched it off on the dashboard. Either side can switch a feature off at any time.
- You must not try to bypass, hide, disable or work around the permissions, notices and controls that Android or the DEVICE LINK app present to the person using the phone.
- You must stop monitoring, and remove the device from your account, when you are no longer entitled to supervise it.

## 7. Responsibilities of parents and device owners

- Use monitoring in a way that is proportionate to the child's age and maturity, and talk with the person being supervised about what is shared.
- Follow the laws that apply to you about privacy, communications and the supervision of children. These laws differ between countries and regions, and you are responsible for knowing them.
- Keep what you see on the dashboard confidential. Do not publish it, and do not use it to harass, shame, threaten or control anyone.
- Protect your own devices and your login so that other people cannot see the dashboard.

## 8. Prohibited use

You must not use DEVICE LINK to:

- monitor, track or collect information about a person without lawful authority or without that person's knowledge where it is required;
- stalk or harass anyone, or to monitor a partner, former partner, colleague or other adult in secret;
- attempt to read private conversations, passwords or the private data of other apps, or to circumvent Android security and privacy protections;
- access another person's account, device page or data, or probe, scan or attack the service;
- upload unlawful content, or send traffic that overloads or disrupts the service;
- reverse engineer, copy or resell the service, or use automated tools to create accounts or pairing codes.

## 9. Accuracy of data and availability of the service

- Information comes from the phone and depends on its settings, battery, network, Android version and the permissions granted. It may be delayed, incomplete or wrong, and a device shown as "offline" may simply be out of coverage.
- DEVICE LINK is not an emergency or safety service. Do not rely on it to detect danger or to contact someone in an emergency.
- The service is provided "as is" and "as available". It may be interrupted for maintenance, for hosting reasons or because of events outside our control. We do not guarantee any level of uptime.

## 10. Suspension and termination

- We may suspend or end an account, or suspend or remove a device, if we reasonably believe these Terms have been broken, the law requires it, or security demands it. Administrators can approve, suspend or remove devices and suspend or delete accounts.
- You can delete your account yourself under Settings in the dashboard. Deleting it ends your access and deletes data as described in the Privacy Policy.
- Sections that by their nature should continue after termination (for example intellectual property, limitation of liability and disputes) continue to apply.

## 11. Intellectual property

The DEVICE LINK name, logo, design, software and content are owned by us or our licensors and are protected by law. We give you a limited, personal, non-exclusive, non-transferable licence to use the service in line with these Terms. Information that your devices share remains information about the people concerned; we use it only to provide the service as described in the Privacy Policy.

## 12. Limitation of liability

To the fullest extent permitted by law, we are not liable for indirect, incidental, special or consequential loss, for loss of data, profit or goodwill, or for harm that results from relying on information shown by the service, from a device being offline, or from misuse of the service by you or anyone else. Our total liability for any claim relating to the service is limited to the amount you paid us for the service in the twelve months before the claim, which for a free account is zero. Nothing in these Terms limits liability that cannot lawfully be limited, including liability for death or personal injury caused by negligence, or for fraud.

## 13. Changes to the service and to these Terms

We may change or discontinue features. When we make a material change to these Terms or to the Privacy Policy we publish a new version number, show what changed, and ask you to review and accept the new version before you continue to use the dashboard. Small corrections that do not change your rights may be published without asking again. Earlier versions and your past acceptances are kept as a record.

## 14. Contact and disputes

Questions, complaints and notices about these Terms: {{CONTACT_EMAIL}}.

If you have a problem, please contact us first so that we can try to resolve it informally. If it cannot be resolved, the laws of the place where the operator is established govern these Terms, and the courts of that place can hear the dispute, unless the law that protects you as a consumer says otherwise.
"""

PRIVACY_V1 = """
## 1. Who we are and what this policy covers

This Privacy Policy explains how {{OPERATOR_NAME}} ("we", "us") handles personal information in DEVICE LINK, including the website, the parent and administrator dashboards, the device pages and the companion Android app. Contact details are in section 16.

## 2. Information you give us when you register

- Your full name and email address.
- Your password. We never store the password itself, only a salted hash made with scrypt.
- Your account type (Parent / Guardian or Individual user).
- A record that you accepted the Terms of Service and Privacy Policy: which versions, when, and the IP address and browser details used at the time.

## 3. Information collected when you use the website

- Login sessions: a random session token (stored only as a keyed hash), the IP address, the browser's user-agent text, and the creation and expiry times.
- Security and activity logs: events such as registering, logging in, failed logins, password resets, creating or revoking pairing codes, switching monitoring features on or off, device approvals and administrator actions. Each entry holds the time, the account email or device ID involved, the action, and the IP address.

## 4. Device information collected when a phone is connected

When a phone is paired, we receive and store:

- the device name, manufacturer, model, Android version and app version;
- the time it registered, the time it was last seen, the IP address of its latest connection, and a history of connection sessions;
- a secret device token, stored only as a keyed hash;
- basic status: battery level and whether it is charging, total and free storage, and network type and network name (for example "Wi-Fi").

## 5. Optional information, only with the phone user's consent

The following categories are stored only while two conditions are both true: the person using the phone has switched the feature on in the DEVICE LINK app, and the parent has not switched it off on the device dashboard. Each category is separate.

- App usage: for each app, the daily foreground time and number of launches.
- Call log: number, contact name if available, direction (incoming, outgoing, missed), duration and time.
- SMS: sender or recipient number or name, direction, time and message text, where Android allows the app to read it.
- Notifications: app name, title and text of notifications the person chooses to share.
- Location: latitude, longitude, accuracy and time.
- Live screen view: while a session that the phone user approved is running, screen images pass through our server to the parent's browser. We relay them and do not store them.

DEVICE LINK has no feature that reads other apps' private data or passwords, and it relies on the permissions that Android grants.

## 6. Why we use information

- To run accounts and show the dashboards, device pages, alerts (such as low battery) and usage reports.
- To keep the service secure: authenticating users, limiting abuse, investigating incidents and keeping an audit trail.
- To let administrators approve devices, manage accounts and enforce the Terms.
- To send a password reset email, if email is configured.

We do not use information for advertising, profiling or selling to others. For the optional categories in section 5, the basis for processing is the consent of the person using the phone, and the parent's authority over a child's device where that applies.

## 7. Who can see information

- Parents: the account holder linked to a device can see that device's information. Accounts cannot see each other's devices.
- The person using the phone: sees on the phone what the app is set to share.
- Administrators: the owner console shows account names, emails, account types, status, device counts and last login time, device identifiers, names, models, status, owner email and last-seen time, pairing code status, and the audit logs. It has no screens that show call, SMS, notification, location or screen content.
- The operator's technical staff and hosting provider could technically reach stored data through database or server access. We intend to use that access only for operating, securing and repairing the service, or where the law requires.

## 8. Sharing with third parties

We do not sell personal information and do not share it for advertising. The following parties handle information to provide the service:

- Our hosting provider (Render) runs the website, server and database, so all stored information is processed there. Data is stored in the region chosen for that hosting.
- An email service, only if the operator has configured one for password reset emails. It receives your email address and the reset link.
- OpenStreetMap: the "Open in map" button opens a link to openstreetmap.org that contains the coordinates. This happens only when you click it, and your browser then connects to OpenStreetMap under its own policies.
- Authorities, if we are legally required to disclose information.

## 9. Storage and security

- Connections to the hosted website use HTTPS, which the hosting provider supplies, so data is encrypted in transit.
- Passwords are stored as salted scrypt hashes. Session tokens, device tokens and pairing codes are stored only as keyed hashes. Pairing codes expire and work once.
- Access is checked on every request: parents reach only their own devices, and administrators use a separate login and session.
- We apply rate limits, input validation and security logging.
- We do not add our own application-level encryption to the data in the database. Protection of stored data depends on the hosting provider's controls and our access rules.
- No online service is completely secure, and we cannot promise that information will never be accessed without permission.

## 10. How long we keep information

- Call, SMS, notification, location and app-usage records, connection history, alerts and audit logs are deleted automatically once they are older than the retention period set by the administrator (90 days unless changed). The deletion job runs when the server starts and about every six hours while it is running.
- Removing a device, as a parent or as an administrator, deletes that device and the information stored about it straight away.
- Deleting your account removes your profile, sessions, pairing codes, alerts, policy acceptance records and every device that only you own, together with that device's data. Audit log entries that mention your email address or device IDs may remain until they pass the retention period above.
- Our hosting provider may keep backups for a period that we do not control.
- Account, device and policy-acceptance information is kept while the account exists.

## 11. Your choices and rights

- Access: you can see your information in your dashboard. To ask for anything else, contact us.
- Correction: you can change your name under Settings. To correct your email address, contact us.
- Deletion: you can delete your account yourself under Settings, and you can remove any device from its settings page.
- Withdrawing consent: the person using the phone can switch features off in the app or stop sharing, a parent can switch features off on the device page, and removing the device ends all collection from it.
- Complaints: you can contact us, and you may also have rights under the law where you live, including the right to complain to a data protection authority.

## 12. Children

DEVICE LINK accounts are for adults. Information about a child reaches the platform only through a phone that a parent or guardian has paired and that the child's app has chosen to share. Parents are responsible for supervising proportionately and lawfully. A parent or guardian can ask us to delete information about a child, or can remove the device at any time.

## 13. Cookies and sessions

DEVICE LINK uses only strictly necessary cookies: "dl_session" for dashboard logins and "dl_owner" for administrator logins. They are HttpOnly, SameSite=Lax and marked Secure on HTTPS. A login lasts until you close the browser, or up to 7 days if you choose "Remember me". We do not use advertising, analytics or tracking cookies.

## 14. Security incidents

If we learn of a security incident that affects personal information, we will investigate and contain it, and we will tell affected account holders and the authorities where the law requires, without undue delay.

## 15. Changes to this policy

When we make a material change we publish a new version number, show what changed, and ask you to review and accept it before you continue. Earlier versions and your acceptances are kept as a record.

## 16. Contact and privacy requests

For privacy questions, access, correction or deletion requests, or complaints: {{CONTACT_EMAIL}}.
"""
