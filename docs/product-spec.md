# UP Live Events: product spec

What we are building in v1.2 and v1.3, who it is for, and why. How it is built, and what has to change to get there, is in [architecture.md](architecture.md).

- **v1.2 goes live:** 25 January 2027 (target)
- **Public launch:** after v1.3

## The problem

People in Uttar Pradesh hear about tech events by luck: a forward in a college group, a friend, a LinkedIn post. Events are spread over many platforms, and no single place lists them all.

Our own site, Lucknow Live Events, does not solve this yet because it is almost empty. On 23 December 2026 we searched by hand and found nine upcoming Lucknow events that belong on the site. The current sources and rules would have listed none of them:

| Why it was missed | Events |
|---|---|
| We read Luma's featured list, not organizers' own calendars | 3 |
| We don't read Meetup | 2 |
| We don't read FOSS United | 1 |
| We accept only Luma events tagged "Tech", and this one was tagged "AI" | 1 |
| We don't read Unstop's "competitions" | 1 |
| It was only on a ticketing site with no feed we could find | 1 |

Looking back over the previous 90 days gave the same picture: of 37 Lucknow events we could find, the current sources cover about 10.

The events exist. We are not reading the places they are posted.

## The product in one line

**The most complete list of tech, startup, design, product and college fest events in Uttar Pradesh, nearest first.**

The site is renamed from Lucknow Live Events to **UP Live Events**, by UPAI Labs Foundation. It moves to a new address, announced before v1.2 goes live. Old addresses redirect permanently.

## Who it is for

| Person | What they need from us |
|---|---|
| Student | Free events and hackathons they can enter, before registration closes |
| Working developer, designer or founder | Meetups near them that are worth an evening or a Saturday |
| Community or group admin | One link or feed to share, instead of hunting for posts |
| Organizer | More people at their event, with no extra form to fill in |

Most visitors arrive on a phone, from a link someone shared.

## Principles

1. **Missing a UP event is the failure.** Showing an extra event is a small annoyance. When a rule is unsure, it keeps the event or asks an admin. Every event a rule rejects can be looked up, with the reason.
2. **Every listing is real.** Details come from the organizer's platform or from an admin who checked the page. We don't guess, and we don't use AI to fill gaps.
3. **Nearest first.** A student in Kanpur should see Kanpur first, not Noida.
4. **One tap to the official page.** We help people find events. Registration stays with the organizer.
5. **Let people choose.** Offer one good filter instead of many controls competing for attention.

## How we will know it works

| Measure | Target | How it is checked |
|---|---|---|
| UP events we list, out of 10 found by hand in groups and on platforms | 9 of 10 | Every week, in a different set of cities |
| Upcoming in-person events, not counting closed ones | At least 5 each for Lucknow, Kanpur and Noida | From the API |
| Time from posting to listing, for organizers we follow | About 7 hours at most | 3 events a week, by hand |
| Listings with a wrong date, wrong city or dead link | 0 in a sample of 20 | Every week, by hand |
| To-do items older than 24 hours | 0 | Mission Control, with an alert |

The first measure matters most. Every event found in the weekly check is **added the same day** and given a reason: never read, rejected, held or hidden. The reasons decide which source or rule we work on next.

A maintainer, with a backup, does the daily check of [Mission Control](#mission-control-admin) and the weekly checks above.

## What gets listed

**Topics:** tech, startup, design, product, and college tech fests, including their contests. Each fest contest is its own listing. A contest uses its own type; "Fest" is only for the fest's main listing.

**Not listed:** events that are only about fitness, gaming, music or food. An event tagged both "AI" and "Fitness" stays. Events with no tags stay. Admins can hide anything that slips through.

**Where:**

| Event | Listed? |
|---|---|
| In person or hybrid, anywhere in Uttar Pradesh, including towns that aren't in our city list | Yes |
| In person or hybrid, in Delhi, Gurugram or Faridabad | Yes. People treat the NCR as one area. These are a bonus and don't count toward our completeness goal |
| In person, clearly somewhere else | No |
| In person, location missing or unclear | Held until an admin confirms the city |
| Online hackathon or workshop on an Indian platform | Yes |
| Anything online run by a UP community or UP college | Yes |
| Online, from an organizer we found automatically and don't know yet | Held until an admin says whether it is a UP community |
| Other online quizzes and case contests | No. There are hundreds, and they would bury everything else |

### How long an event stays

| Stage | When | Where it appears |
|---|---|---|
| Active | Until registration closes. If the platform gives no deadline, until the event ends | Main sections |
| Registration closed | From the deadline until the event's last round ends | Grayed out, in the last section |
| Closed, end date unknown | For 30 days after the deadline | Grayed out, in the last section |
| Ended | After the last round | Not in any list. The event's page keeps working for 6 months, then the event is deleted |

We use the platform's real event dates whenever it gives them. Some platforms show only the registration period, and we never present that as the event's date. If there is no event date yet, we show "Date to be announced" with the deadline.

## Sources

| Source | Today | v1.2 |
|---|---|---|
| Luma | Featured events near Lucknow, "Tech" tag only | Featured events across UP and NCR, plus organizers' own calendars |
| GDG | 8 Lucknow chapters | Every UP chapter (42 found) |
| Figma, Tableau, Salesforce and Startup Grind communities | No | Yes. They run on the same software as GDG |
| Unstop | Hackathons and workshops matching "Lucknow" | All UP and NCR hackathons, workshops and competitions; online hackathons and workshops; online contests by UP organizers |
| Meetup | No | UP groups, including the AWS student groups |
| FOSS United | No | UP and Delhi chapters |
| Devfolio | No | Yes |
| Hack2skill | No | Yes |
| Links people submit | Stored, but never published | An admin can turn one into a listing |

Sources are read every 6 hours instead of once a day. With all of these sources, the 90-day sample of 37 Lucknow events would reach 32, or 86%. Submissions and the weekly check have to close the rest.

**Finding new organizers.** When a Luma event in UP is accepted, we start following its organizer automatically. That alone is not enough: on 23 December, Luma featured 51 events around Noida, 2 in Lucknow, and none in Kanpur, Prayagraj or Agra. So v1.2 also ships with a hand-made starting list of organizers, groups and chapters for every large UP city, and the weekly check adds to it.

**Meetup** accounts for 16 of the 37 Lucknow events we found, so it is part of v1.2. We turn it on only if its terms of use allow it. Otherwise the source stays off, and an admin adds its UP events by hand every week.

## v1.2: the full site with full data

### Explore page

The design is the [approved prototype](https://claude.ai/artifact/5gyScjtDYH6DUZMsQxXtLA), with the changes in this document. The calendar, communities and event pages, the phone menu and filters, the gray dark mode and the new name are not in the prototype yet. The maintainers will add those designs first, and work on those parts starts after that.

**Sections.** The default order is nearest first:

1. **Your city**
2. **Nearby:** other cities within 150 km, closest city first
3. **Rest of UP and NCR,** closest city first
4. **Online,** starting with events by UP communities and colleges
5. **Registration closed,** in the same order as above

Each city shows 6 events, Online shows 12 and Registration closed shows 6, each with **Show all** and the total. Links at the top jump to each section. Without these limits, about 200 national online hackathons and workshops, or 23 contests from one fest, would push everything else off the screen.

**Order inside a section.** By date. An event that is already running is placed by its registration deadline, or by its end date if it has none, so a month-long hackathon doesn't sit on top for weeks. Events without a date come last.

**Other sorts:**

- **Date:** Happening now, This week, Next week, Later, Date to be announced
- **Deadline:** soonest registration deadline first, then events without one

In every sort, UP and NCR events come before Online, and closed events come last.

**Never a blank page.** If the visitor's city has nothing, one line says so and the next section follows. If filters match nothing, the page offers to clear them. Search also finds closed events.

**A card shows** the cover, platform, title (two lines at most), organizer, date, city or "Online", registration status and the Popular tag. Cost appears only if we know it. Cards never say "Not stated". The cover is the event's own poster when the platform gives one. If there is none, or it doesn't load, the card uses the prototype's drawn cover.

### What changes from the prototype

| Prototype | v1.2 |
|---|---|
| Name and hero | "UP LIVE", new text for UP. The Lucknow skyline and landmark labels stay |
| Scope tabs, Platform, Who can join, Registration toggle | Move into the Filters panel |
| 14-day strip | Stays. Tapping a day sets the Date filter. On phones it scrolls inside its own box |
| Floating hero cards | Stay on wide screens, using the visitor's city |
| "Synced 06:00", footer engine status | Stay, showing the real last and next refresh |
| "40 km" text and radar drawing | Removed. The card inviting people to submit a link stays |
| Drawn covers on every card | The fallback for events without a poster |
| Quick search (Ctrl K), grid and list views | Stay |
| Cards that are buttons | Become links, so long-press, copy and open in a new tab work |
| Dark mode | Neutral dark gray and near-black instead of dark blue. Follows the device setting until the visitor changes it |
| Navigation on phones | Hidden in the prototype. Add a menu with Explore, Calendar, Communities, Submit and About |
| Hero on phones | Shorter, so the city line and the first event are visible without scrolling on a 360 × 800 screen. Sort is available too |

### Choosing the city

- On the first visit, we guess the city from the visitor's IP address. We don't store the address with the visitor's choice or activity.
- The guess is always visible and easy to change: `Showing events near Lucknow · Change · Use my location`. If we couldn't guess, the line says so and starts with Lucknow.
- **Change** opens a searchable list of every place we know, including places with no events right now.
- **Use my location** asks the browser for permission only after the visitor taps it, never when the page loads. The nearest city is worked out on their device. Their exact location is never sent to us. If permission is refused or fails, we say so in one line and open the list.
- The choice is remembered on that device. If the browser blocks storage, everything still works and the choice lasts for that visit.
- Visitors outside UP and NCR start with Lucknow.

**Your city** only changes the order of events. It never hides anything. The **City filter** limits the results. The two are always labeled differently.

### Filters

The Filters button opens one panel. On phones it is a full-height sheet.

| Category | Options |
|---|---|
| City | Every city that has events |
| Type | Hackathon, Workshop, Meetup, Competition, Conference, Fest |
| Date | Today, This weekend, This week, This month, pick dates, Date to be announced |
| Format | In person, Online, Hybrid. A hybrid event also appears under In person and Online |
| Registration | Can still register (everything not closed), Closing soon, Closed |
| Cost | Free, Paid |
| Who can join | Everyone, Students, Professionals |
| Topic | AI, Web, Cloud, Data, Security, Design, Product, Startup, Open source and others |
| Platform | Luma, GDG, Figma, Unstop and others |
| Popular | Only popular events |

- Options and categories with no events are not shown. Each option shows its count.
- Two choices in one category mean "either". Choices in different categories mean "both".
- Type, Cost, Who can join and Topic have a "Not stated" option when a platform left the detail out, so those events can still be found.
- Active filters appear as chips that can be removed one at a time.
- Filters are part of the page address, so a filtered page can be shared or bookmarked. "This weekend" stays "this weekend": a link shared today still works next week.

### Registration status

| Status | Meaning | How it looks |
|---|---|---|
| Open | Registration is open | Normal card, with the deadline if we know it |
| Closing soon | Registration ends within 7 days | Highlighted deadline. Countdown in the last 48 hours |
| Closed | The deadline has passed, or the event is full or waitlist only | Grayed-out card in the last section |
| Not stated | The platform doesn't say | Normal card, no claim about registration |

Closed events stay so that people who registered can still find the event, its dates and its link. Everyone else sees at a glance that they are too late. Gray cards must still be readable and must open normally.

### Popular tag

A small "Popular" tag on events that many people open. It goes to the most-opened 10% of listed events over the last 7 days, as long as at least 10 different browsers opened them. In-person and online events are counted separately, so national hackathons don't take every tag. Hybrid counts as in person.

There is no "sort by popular".

Where a platform shows its registration number publicly, the event page shows it too. It does not affect the tag.

### Event page

Selecting a card opens the side panel from the prototype. Every event also has its own page with the same content, for shared links and search engines. It shows:

- cover, title, organizer, date and time in IST, venue and city
- registration status, deadline and the button to the official page
- who can join, cost, type and topics, with "Not stated" where we don't know
- the description, when we last checked it, and a note that the official page has the final word
- add to calendar, copy link, share and **Report a problem**, which replaces the contact email in today's sidebar
- every platform link, if the event is posted in more than one place
- up to 3 more events in the same city, because most visitors land here first

A link pasted into WhatsApp always shows the title, date and city, and a preview image if share images ship.

| If the event is | The page says |
|---|---|
| Cancelled by the platform | "Cancelled by the organizer". It leaves the lists at the next refresh |
| Ended | "This event has ended" |
| Hidden, removed or unknown | "This event is no longer listed", with events nearby |

### Calendar and feeds

- A month calendar that starts with the visitor's city as a removable filter, and in-person events only. An event longer than 3 days appears on its first and last day. A line says how many events have no date yet.
- **Calendar subscription:** new events appear in the visitor's own calendar. It follows the filters shown on the page, including the city. The button offers Google, Apple and Copy link, and explains that the calendar app decides how often it refreshes.
- **JSON feed:** a documented format that other tools can rely on, with the same filters. Bots and community sites read this. The site itself does not post to WhatsApp.

### Communities, About and Privacy

- **Communities:** grouped by city, from our sources and approved submissions, each linking to its events. The form to suggest a community stays.
- **About:** rewritten for UP, with the platforms we read.
- **Privacy:** a short page on the city guess, the random browser ID behind the Popular tag, submitted links and server logs.
- **Topics:** the page goes away. Topic is a filter.

### Submitting an event

No account is needed. The visitor pastes a link, can add a note (date, place, contact), and gets one of three answers:

1. **Already listed:** a link to the event.
2. **From a platform we read:** "Saved. If we follow this organizer, it appears within about 7 hours. If not, someone will add it."
3. **Anything else,** including a post or an image: "Saved. Someone will check this page."

Every link reaches an admin. They can create the event by hand and, where the platform allows it, follow the organizer so later events arrive on their own.

### Mission Control (admin)

It opens on one **To do** count, with the age of the oldest item. Four lists feed it, and they need a daily check, because real events stay invisible until someone looks:

- **Needs location:** set the city and publish, or hide.
- **New organizers:** say whether each one is a UP community. If it is, its online events appear at the next refresh.
- **Submissions:** create the event, or follow its organizer.
- **Reports:** problems visitors reported, including organizers asking for removal.

Admins can also:

- **Create an event.** Required: title, link, start date or "to be announced", and a city or "online".
- **Hide** an event. It stays hidden, even though its platform still lists it.
- **Correct** a field. Later refreshes don't change it, and Mission Control says so if the platform's own value changes afterward. A correction can be undone.
- **Separate** two events that were wrongly shown as one.
- **Pause** a source to stop reading it and keep its events, or **block** it to remove its events too.
- **See rejected events** with title, link and reason.

In-person events from organizers we find automatically go live without approval. Mission Control keeps its current look.

### Every screen

- **Responsive.** Every page works from a 360 px phone to a wide desktop, with no sideways scrolling, touch targets of at least 44 px and text of at least 12 px.
- **Light and dark** on every page.
- **Accessible.** WCAG 2.2 AA contrast and full keyboard use. No information carried by color alone. Focus moves into the side panel and back, result counts are announced, reduced motion is respected, and a skip link passes the hero.
- **Clear states.** Loading, empty and error states on every page that loads data. An error never looks like "no events".

### If time runs short

Cut in this order: share images, the Communities redesign, the Topic filter, quick search, list view, the month calendar (the subscription stays), the Popular tag. Event sources are never cut.

## v1.3: reach, then launch

v1.2 makes the site worth visiting. v1.3 takes the events to where people already are.

- **WhatsApp digest,** posted by an existing bot that reads our JSON feed
- **Discord bot** that posts new events and answers "what's on in my city?"
- **Search pages** per city and topic, published only when they have real events
- **Clash checker:** what else is on that date in that city
- **Embeds and a "Listed on UP Live Events" badge** for colleges and communities
- **Click reports** that show organizers how many people we sent
- **Sign-in and manual event entry** for organizers
- **More platforms,** chosen by which missed events they would have caught
- **Launch readiness:** error tracking for the API and website, automatic checks for vulnerable packages, and a history of admin changes in Mission Control. These come before the public launch

## Not planned

A mobile app, visitor profiles, comments, likes, AI-written summaries, and states other than UP. The place list and sources are data, so another state could be added later.
