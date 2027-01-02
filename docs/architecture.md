# UP Live Events: architecture

How v1.2 is built, what has to change to get there, and what v1.3 needs from it. What it does for users is in [product-spec.md](product-spec.md). Setup and commands are in the [README](../README.md).

"Today" means the `develop` branch on 30 December 2026. "Checked live" means tested with real requests to the platform on 23 December.

**Contents:** [Overview](#the-system-at-a-glance) · [From today to launch](#from-today-to-launch) · [1. Adapters](#1-adapters-one-file-per-platform) · [2. Places](#2-where-an-event-takes-place) · [3. Rules](#3-rules-keep-unless-there-is-a-reason-not-to) · [4. Dates](#4-dates-and-the-life-of-an-event) · [5. Storing](#5-storing-events) · [6. Schedule and failures](#6-running-every-6-hours) · [7. API](#7-api) · [8. Website](#8-website) · [9. Hosting](#9-hosting-and-deploys) · [10. Security](#10-security-and-privacy) · [11. Work plan](#11-work-plan)

## The system at a glance

```text
 Luma  Bevy  Unstop  Meetup  FOSS United  Devfolio  Hack2skill
   |     |      |       |         |          |          |
   +-----+------+-------+----+----+----------+----------+
                             |   every 6 hours
                    engine/sources/*.py        one file per platform
                             |
                       NormalizedEvent         one shape for all
                             |
        admin corrections -> locate -> classify -> rules
                             |
                          store.py             insert or update
                             |
              recheck -> cleanup -> duplicates -> popular
                             |
                        PostgreSQL
                             |
                      FastAPI /api/v1
                 /           |           \
          Next.js site   JSON feed    calendar feed
                             |
                    bots and other sites
```

What stays the same: Python engine, FastAPI, PostgreSQL, Next.js, no AI, no queue. Only `engine/http.py` makes network calls. Engine runs are safe to repeat: a second run with the same data writes nothing.

## From today to launch

What exists, and what has to happen to it in v1.2. **Change** means the code exists but would clash with the design. Everything marked **Add** is new.

| Area | Item | Today | Action | Details |
|---|---|---|---|---|
| Engine | Runner, change detection, HTTP client | Solid | Change: recheck, lock, loop, `post`, survive bad rows | [1](#1-adapters-one-file-per-platform), [4](#4-dates-and-the-life-of-an-event), [5](#5-storing-events), [6](#6-running-every-6-hours) |
| Engine | Bevy, Luma, Unstop | Lucknow only | Change: UP and NCR, new contract, correct dates | [1](#1-adapters-one-file-per-platform), [4](#4-dates-and-the-life-of-an-event) |
| Engine | FOSS United, Devfolio, Hack2skill, Meetup | – | Add | [1](#1-adapters-one-file-per-platform) |
| Engine | Places, type and topic, duplicates, popular | – | Add | [2](#2-where-an-event-takes-place), [3](#3-rules-keep-unless-there-is-a-reason-not-to), [5](#5-storing-events), [7](#7-api) |
| Engine | 40 km rule, Lucknow checks, `allowed_organizers` | In use | Remove, with their tests | [2](#2-where-an-event-takes-place), [3](#3-rules-keep-unless-there-is-a-reason-not-to) |
| Data | Columns, `event_clicks`, `origin` | – | Add, in one migration | [5](#5-storing-events) |
| Data | "Lucknow" and "free" defaults | On | Remove | [5](#5-storing-events) |
| Data | Unused columns and `moderation_queue` | Unused | Remove, in a last migration | [5](#5-storing-events) |
| API | Lists and filters | Basic | Change; old names stay until the end | [7](#7-api) |
| API | JSON and calendar feeds | JSON tied to the events API, calendar partly invalid | Change | [7](#7-api) |
| API | Sections, facets, places, location, status, clicks, reports, communities | – | Add | [7](#7-api) |
| Site | Layout, colors, name | Sidebar, dark only, three names | Change | [8](#8-website) |
| Site | Explore, event, calendar, communities, submit, about | Old design, 11 hard-coded communities | Change | [8](#8-website) |
| Site | Filter panel, city picker, side panel, privacy, share images | – | Add | [8](#8-website) |
| Site | Topics page, Vercel Analytics, Featured button | In use | Remove | [8](#8-website), [9](#9-hosting-and-deploys) |
| Admin | To do, held events, corrections, hide, separate, create, follow | – | Add | [5](#5-storing-events), [7](#7-api) |
| Admin | Submitted links | Matched to listed events for admins only, by `canonical_url` | Change: tell the visitor too, and use the link rules for duplicates | [5](#the-same-event-on-two-platforms) |
| Admin | Suggested communities | Approve, reject, and remove approved ones | Keep | – |
| Admin | Sources | One form per platform | Change: one form, pause, block, community switch | [1](#1-adapters-one-file-per-platform), [5](#5-storing-events) |
| Hosting | Dev deploy | Builds at start, weak check | Change | [9](#9-hosting-and-deploys) |
| Hosting | Production, backups, domain | – | Add | [9](#9-hosting-and-deploys) |
| Hosting | Engine schedule | Cron file | Change to a service | [6](#6-running-every-6-hours) |
| Contributors | README and CONTRIBUTING | Disagree on claiming issues; describe a Lucknow site | Change, before issues open | [11](#11-work-plan) |

The single admin login stays. v1.3 adds users, roles and an organizers table. They can wait, because every admin route already goes through one check.

## 1. Adapters: one file per platform

**Today** a new platform means editing the adapter registry, the admin validation, the admin form and the seed script, as well as writing the adapter.

**In v1.2** everything about a platform lives in `engine/sources/<platform>.py`:

```python
class Config(SourceConfig):               # SourceConfig adds: city, up_community
    chapter: str


class FossUnited:
    platform = "fossunited"
    label = "FOSS United"
    link_hosts = ("fossunited.org",)      # submitted links we recognise
    online_types = ()                     # online events accepted from anywhere in India
    Config = Config                       # validates config_json
    default_sources = [
        SourceSeed(
            name="FOSS United Lucknow",
            base_url="https://fossunited.org/c/lucknow",
            config={"chapter": "lucknow", "city": "lucknow", "up_community": True},
        ),
    ]

    async def list_events(self, config): ...
    def external_id(self, item): ...
    async def fetch_detail(self, item): ...
    def to_event(self, raw, config): ...
    async def recheck(self, external_id, url, config): ...


ADAPTER = FossUnited()
```

- **Registry.** `engine/sources/__init__.py` collects every module in its folder that defines `ADAPTER`. This costs a few lines and needs no framework. A duplicate key or a missing attribute fails at startup and in tests.
- **Settings.** `SourceConfig` is the shared base, with `city` (used when the platform gives no location) and `up_community`. Unknown keys are refused. These models replace the per-platform checks in `admin_service.py`. The one that refuses a Luma source without a category or host filter goes, because it would block following a whole calendar. The checks for wrong types and out-of-range values stay, with their tests. Use strict types: by default Pydantic accepts `true` or `"80.95"` as a coordinate, which the API refuses today.
- **Admin form.** A platform dropdown and a JSON box, prefilled from the adapter's first default source and validated by the API. It needs no change for a new platform, and it is used too rarely to justify a generated form.
- **Seeding.** The engine inserts missing `default_sources` when it starts, matched by platform and name. It never updates existing rows: changing a default later needs a data migration.

| Method | Needed? | Purpose |
|---|---|---|
| `fetch_detail(item)` | Yes | May return a `Rejection` without making a request, when the listing row already shows the event is outside our area. The runner counts it |
| `recheck(external_id, url, config)` | Yes, except where the listing keeps closed events | Look at one known event after it has left the listing. Returns details, `SEEN` (it exists, nothing to update) or `None` (gone) |
| `related_source(raw)` | Optional | A `SourceSeed` for the organizer of an event, so we can follow them |
| `source_from_url(url)` | Optional | A `SourceSeed` for a link someone submitted |

### The event shape

Adapters report what the platform said and guess nothing. `NormalizedEvent` gains:

```python
class Place(BaseModel):
    country: str | None = None
    state: str | None = None
    city: str | None = None
    locality: str | None = None
    venue: str | None = None
    address: str | None = None
    lat: float | None = None
    lng: float | None = None

places: list[Place] = []              # input to locate(); not stored
tags: list[str] = []                  # input to classify() and the topic rule; not stored
mode: Literal["online", "offline", "hybrid"] | None
type_hint: str | None                 # what the platform calls it, e.g. "hackathon"
audience: list[str] = []
organizer_ref: str | None             # the platform's own organizer ID
platform_name: str                    # "GDG", "Figma"; several share the key "bevy"
registration_deadline: UtcDatetime | None
registration_closed: bool | None      # None if the platform says nothing
registration_count: int | None        # only if the platform shows it publicly
date_tba: bool = False
is_cancelled: bool = False
```

Only the runner sets city, visibility, type and topics.

### One bad row must not stop a platform

Today an unexpected error while reading one event fails the whole source, and nothing from it is saved. v1.2 reads hundreds of Unstop events from all over India, so one odd row in Chennai would drop every UP event.

- Any error while reading one event counts as `invalid`, and the run continues.
- A bad optional field (link, image, coordinates, end date) is dropped, not the event.
- A run in which every event is `invalid` or `detail_failed` counts as failed.

**Tests:** one broken row in a list of good ones.

### What each adapter reads

These are the platforms' own website APIs and feeds. Most are undocumented and can change without notice, which is why each one is isolated and tested against saved responses, never live calls. Each adapter also has a saved example of an event that is gone.

| Platform | Listing | "Gone" looks like | Notes |
|---|---|---|---|
| `luma` | `discover/get-paginated-events` around a point; `calendar/get-items` for one organizer | 404 | The config holds a point or a calendar ID. A point near Noida also returns Delhi and Gurugram |
| `bevy` | `/api/event_slim/for_chapter/<id>/` | 403 on the event while the chapter listing works | Same API on `gdg.community.dev`, `friends.figma.com`, `usergroups.tableau.com`, `trailblazercommunitygroups.com` and `www.startupgrind.com`. The config gains a `host`, limited to this list. IDs repeat across hosts, so `external_id` is `<host>:<id>`. GDG keeps the plain ID, so stored events still match |
| `unstop` | `opportunity/search-result` by type and region | 200 with `competition: null` | See below |
| `meetup` | `/<group>/events/ical/` | 404 | The file has no venue, so use the group's `city`. One of two groups tested returned 404, so check each group's address before adding it |
| `fossunited` | `/c/<chapter>/rss.xml` | 404 | `published` is the start time. End time and venue are in the entry's HTML. Use the feed's event ID, not the page name: "dec-2026" repeats across chapters |
| `devfolio` | `POST /api/search/hackathons`, types `application_open` and `upcoming` | 404 on `/api/hackathons/<slug>` | Events leave the list when applications close |
| `hack2skill` | `/api/v1/innovator/public/event/list` | Missing from the list | Closed events stay in the list, so it needs no `recheck`. No event dates or city |

`engine/http.py` needs a `post` function next to `get` for Devfolio, with the same retries and logging.

**Unstop** is the largest source and needs the most care:

- **Read the whole list, not a search.** Offline and hybrid hackathons, workshops and competitions took 16 requests and gave 44 UP listings. Searching city by city took 51 or more and gave 40.
- **Read `oppstatus=open` and `oppstatus=closed`.** An event whose registration closed before we first saw it appears only in the closed list. On 23 December, that included one in Lucknow.
- **Online:** hackathons and workshops. For online competitions, fetch details only for organizers that pass the UP name check in section 3.
- **Decide early.** `fetch_detail` runs `locate()` on the listing row and returns a `Rejection` for rows that are clearly outside, so we don't request details for hundreds of events in other states.
- **`start_date` and `end_date` are the registration window, not the event.** See section 4.

### Following organizers

Luma's featured list shows only some events. Of the 5 upcoming Lucknow events we found on Luma, 3 appeared only on organizers' calendars.

When an accepted Luma event takes place in UP, the runner adds the organizer's calendar as a source with `origin = 'found'`, unless a source with that calendar ID exists. It is read from the next run onward. Because a national organizer may hold one event here, its **online** events are held until an admin says whether it is a UP community.

This only finds organizers who have been featured at least once. So `default_sources` starts with a hand-made list for Lucknow, Kanpur, Noida, Ghaziabad, Prayagraj, Varanasi, Agra and Gorakhpur.

## 2. Where an event takes place

`backend/places.py` is a plain Python table used by the engine and the API. It lists UP's district names, their headquarters where the name differs (Robertsganj for Sonbhadra), other well-known towns (Noida, Greater Noida, Vrindavan), and Delhi, Gurugram and Faridabad. A short list covers the need without a map extension, a geocoding service or their cost.

- Each place has a fixed `slug`, coordinates and other names, such as Allahabad for Prayagraj and Kalyanpur for Kanpur. The slug is what appears in page addresses and feeds, so it must never change.
- Names shared with other states are marked: Hamirpur, Pratapgarh, Balrampur, Fatehpur.
- The file also lists Indian states with their common spellings, and large cities outside our area, including nearby ones such as Roorkee, Dehradun, Haridwar, Gwalior, Bharatpur and Panipat.

`locate()` returns **inside** with a city, **outside**, or **unknown**. The first matching line wins:

| # | Evidence | Answer |
|---|---|---|
| 1 | The country is recognised and is not India | Outside |
| 2 | State is UP or Delhi | **Inside, always.** City from the city field, locality or address; else the nearest place within 40 km; else the platform's own text; else "Delhi" for Delhi |
| 3 | State is Haryana | Inside if the city, address or nearest place is Gurugram or Faridabad. Otherwise outside |
| 4 | Another recognised state | Outside. **Unknown** if the city field is a UP or NCR place whose name isn't shared |
| 5 | City or locality is in the table | Inside. If the name is shared, only when coordinates don't put it more than 100 km away |
| 6 | City is a known city outside our area | Outside |
| 7 | The address contains "Uttar Pradesh" | Inside |
| 8 | Coordinates are within 40 km of a place in the table | Inside, nearest place |
| 9 | Coordinates are outside UP's bounding box (23.8 to 30.5 N, 77.0 to 84.7 E) | Outside. **Unknown** if the address names a place or the source has a `city` |
| 10 | The address names a place in the table | Inside |
| 11 | The source's config has a `city` | Inside, that city |
| 12 | Anything else | Unknown |

Reading rules:

- A state we don't recognise counts as missing. It never means outside. Coordinates of 0, 0 count as missing.
- With no state field, a state name at the end of the address counts as the state.
- In an address, the **last** place name wins, and longer names win over shorter ones. Names followed by Road, Marg, Highway, Expressway, Bypass, Campus or Public School are ignored. So "Kanpur Road, Lucknow" is Lucknow, and "IIM Lucknow Noida Campus, Noida" is Noida.
- With several locations, one inside location is enough. Unknown beats outside.
- Online events skip `locate()` and have no city.

**Inside** is published. **Outside** is rejected with a reason. **Unknown** is held for an admin: publishing it could mislead people, and dropping it could lose a UP event. A town that isn't in the table keeps its own name and is sorted last in "Rest of UP and NCR".

Two current behaviors must go. `events.city` is `NOT NULL` with a default of "Lucknow", which would label every unknown event as Lucknow. The Unstop adapter has its own Lucknow check, which would bypass `locate()`.

**Tests:** a table of real cases, including Kalyanpur; Vrindavan without coordinates; an unknown state spelling; coordinates of 0, 0; "Kanpur Road, Lucknow"; "IIM Lucknow Noida Campus"; Hamirpur in Himachal Pradesh; Lucknow with the wrong state; and an event in two cities. The old tests for the 40 km and Lucknow rules change with the code.

## 3. Rules: keep unless there is a reason not to

| Rule | Today | v1.2 |
|---|---|---|
| Dates | Valid, and ended less than a day ago | Same, using the dates from section 4 |
| Place | Within 40 km of central Lucknow, or "lucknow" in the address when there are no coordinates | `locate()` |
| Topic | Luma events need a configured category (seeded as "Tech") or an allowed host | Reject only when an event has tags and **all** of them are off-topic: fitness, running, games, music, food. No tags means keep |
| Online | Only from sources marked `lucknow_community`, or from `allowed_organizers` | See below. `allowed_organizers` is removed |

An online event is accepted if any of these is true:

1. Its source is marked `up_community`.
2. Its organizer's name contains a UP place name or "Uttar Pradesh" as whole words, or a UP college from a short list in `places.py`. On 23 December this matched 16 of 410 open online contests on Unstop, from IIIT Allahabad, MMMUT Gorakhpur, PSIT Kanpur and others. None of them had an address.
3. Its type is in the adapter's `online_types`: hackathons and workshops for Unstop, Devfolio and Hack2skill.

Events accepted by 1 or 2 are marked `is_up_online`, so the site can list them first.

**Unclear is not a reason to reject.** If the format isn't recognised, leave `mode` empty and let `locate()` decide. If there is no event date but there is a deadline, the date is "to be announced". Only an event with neither date is rejected.

**Every rejection can be looked up.** Each run stores the count per reason and up to 20 examples per reason, with title, link and location text. All rejections go to the log. Today only the counts are kept, so nobody can tell which event was dropped.

**Type and topic** come from `engine/classify.py`: the platform's own type and tags first, then whole-word matches in the title. If nothing matches, the value stays empty.

**Price.** Today an unknown price is saved as free. In v1.2, unknown stays unknown.

## 4. Dates and the life of an event

Some platforms publish the registration period where you would expect the event's dates. On Unstop, all 23 contests of IIT Kanpur's Techkriti show 31 December as their end. The fest is 28 to 31 January.

**Unstop event dates,** first match wins:

1. Rounds that start on or after the registration deadline.
2. If there are rounds but none after the deadline: first round start to last round end.
3. The `festival` dates, if they start on or after the deadline.
4. Otherwise "date to be announced".

**Date to be announced** (`date_tba`): store the deadline as `start_at` and the deadline plus 30 days as `end_at`, so sorting and cleanup have something to work with. These two values must never reach a visitor. The API returns null for both, everywhere.

**End dates that make no sense.** Some listings end in 2030 or 2047. An end more than 180 days after the deadline counts as unknown.

**No end time.** Use the start plus 24 hours. Today three places in the code use three different answers.

**Tests:** Techkriti (fest dates), an event with rounds only before the deadline, no date at all, and an end in 2047.

| Stage | Rule | Result |
|---|---|---|
| Active | Registration not closed, event not ended | Normal sections |
| Closed | `registration_closed` is true or the deadline has passed, event not ended | Gray section |
| Ended | `end_at` has passed. For `date_tba`, 30 days after the deadline | Leaves every list. The page stays for 180 days, then the row is deleted. Today rows are deleted after 30 days (`KEEP_DAYS` in `cleanup.py`) |
| Cancelled | The platform says so | Leaves every list at once. The page stays and says it was cancelled |

`date_tba` is checked first when working out the status. Otherwise such an event would say "Happening now" for 30 days.

### Events that leave a listing

Many platforms drop an event from the list when registration closes. After reading a source, the runner calls `recheck` for each of its stored events that has not ended and was not in the listing:

| Result | Action |
|---|---|
| Details or `SEEN` | Mark it as seen, and update it if there are details |
| The request failed | Mark it as seen. A slow or blocked platform must not hide real events |
| `None` | Don't mark it as seen |

An event is hidden when its source has had **at least two successful runs since it was last seen, the latest at least 24 hours after**. Failed runs never count. A returning event is shown again.

If a platform changes a stored event so that a rule now rejects it, such as a move to Mumbai, it isn't marked as seen and leaves the same way. `invalid` and `detail_failed` still count as seen.

An empty listing is normal when `recheck` can confirm what happened to the stored events. Without `recheck`, an empty listing with upcoming events counts as a failed run, as today.

**Tests:** closed registration, a failed run, a failed recheck, an event that is really gone, and a return after being hidden. The old tests for two-miss hiding change with the code.

## 5. Storing events

### Database changes

All v1.2 changes go into **one migration, in issue F1**. Two pull requests that each add a migration can both pass their checks and still break `develop` once merged. No later v1.2 issue adds one, apart from the source settings in F2 (see below) and the final removal of old columns.

New columns on `events`:

| Column | Purpose |
|---|---|
| `registration_deadline`, `registration_closed`, `registration_count` | Registration status and information |
| `platform_name`, `organizer_ref` | As in the event shape. v1.3's organizer accounts need `organizer_ref`: today an organizer is only a name |
| `visibility` | `public`, `held` or `hidden`. Plain text, so v1.3 can add a value for entries waiting for approval |
| `locked_fields` | Corrected fields, each with the platform's value at the time |
| `duplicate_of` | The event this one repeats. `ON DELETE SET NULL` |
| `is_up_online`, `is_popular` | See sections 3 and 7 |

Other changes:

- `city` and `is_free` become nullable, and their defaults are dropped. Existing online events get `city = NULL`, because the default stamped them "Lucknow". The API and admin schemas become nullable **in the same pull request**; otherwise one empty value makes the whole list return an error.
- `mode` gains `hybrid`. Today hybrid events are saved as `offline`.
- The search index gains `city`. Today a search for "Kanpur" can't match on it.
- New table `event_clicks`: `event_id` (`ON DELETE CASCADE`), `visitor`, `day` and `kind` (`open` or `register`), unique together. Counting taps on the official link from day one gives v1.3's click reports a history.
- `manual_submissions` gains `event_id`, so a visitor's report is stored there with the event it is about.
- `sources` gains `origin`: `default`, `admin` or `found`. `ingest_runs` gains `reject_samples`.

**Existing sources need a data migration,** in the same pull request as the code that reads the new settings: `lucknow_community` becomes `up_community`, unused keys are removed, Unstop gets competitions back, and the 8 GDG chapters get `city: lucknow`. Default sources keep their current names, such as "GDG Lucknow (Bevy)", so seeding doesn't add them twice.

### Who can see an event

One filter function is used by every public list and feed: published, `visibility = 'public'`, not expired, not cancelled, not a duplicate, and not from a blocked source. Write the last part as `NOT EXISTS`, because events added by hand have no source.

An event's own page has wider rules, so shared links keep working: ended, cancelled and closed events open normally, and a duplicate redirects to the main event.

### Detecting changes

- City, visibility, type and topics are set **before** the content hash is calculated. When someone adds a town to `places.py`, the next run updates events that were already stored.
- `registration_count` stays outside the hash. Otherwise most events would "change" four times a day.
- An event is new when no row exists for it. Today a row with an empty hash also counts as new, which would fail the whole source with a duplicate key.
- **Unknown never replaces a known city or visibility.** If a venue changes to "TBA", the event keeps its city.
- Moving an event to `public` also sets `published_at`. Today that happens only for new rows, so a released event would stay invisible.

### Admin changes always win

Today a changed event has every engine field overwritten, and an event deleted by an admin comes back on the next run.

- **Corrections.** The form sends only the fields the admin touched, and exactly those are locked. Before `locate()`, the rules and the hash, the runner replaces each locked field in the incoming event with the stored value. Removing a lock restores the platform's value on the next run. If the platform's own value changes later, Mission Control shows both.
- **Dates.** Start, end and `date_tba` lock together. Entering a date clears `date_tba`. Keep today's checks: times need a timezone, the end can't be before the start, and the row is locked while an edit is checked.
- **Hide replaces delete** for events that came from the engine. Hiding or cancelling an event does the same to its duplicates.
- **Visibility.** The engine may move an event from `held` to `public`, and never out of `public` or `hidden`.
- **Pause** a source: we stop reading it, and its events stay. **Block** a source: its events disappear too, and return if it is unblocked. If another active source also lists the event, that source takes it over.
- Default and found sources can't be deleted, because the engine would add them again.

Events an admin creates have the platform `manual` and no source, so the engine never changes or hides them.

**Tests:** a second run writes nothing, one corrected field locks only that field, a removed lock restores the platform's value, hidden events stay hidden, and a released event becomes visible.

### The same event on two platforms

After cleanup, `engine/duplicates.py` compares events from **different platforms** that have not ended and pass the public filter, ignoring `duplicate_of`. Two events match when:

- **in person or hybrid:** same city, starting within 30 minutes of each other, with the same link or titles at least 85% similar (`difflib`);
- **online:** starting within 30 minutes of each other, with the same link or exactly the same cleaned title. Similar titles aren't enough: "HackSphere 2026 Online Hackathon" and "HackVerse 2026 Online Hackathon" score 92%;
- **date to be announced:** the same link only.

Links are compared across `canonical_url` and `registration_url`, without tracking parameters. A bare homepage never matches. If one event could match two on another platform, all of them stay visible.

**The copy published first stays the main one,** even if another platform has better details. Its address, calendar entry and click count don't change, and bots don't announce it twice. The exception is an event added by hand: the platform's copy replaces it, because that one stays up to date. The main event's page shows the links of all copies.

Matches are recalculated on every run and rows are never merged, so improving the rule repairs old mistakes and no platform's data is lost. An admin can separate two events, which locks `duplicate_of`. Redirects are temporary, because a match can be undone.

The duplicate and Popular steps write only when a value changes, and leave `updated_at` alone.

**Tests:** a true match, two contests from one fest, two similar online titles, and a match that stays the same over two runs.

## 6. Running every 6 hours

**Today** the schedule is a cron file that someone installs on the server by hand. The dev server's stack contains only the API and the website, so nothing in the repository runs the engine there.

**In v1.2** Docker Compose gains an `engine` service that uses the API image and runs `python -m engine.run --loop`. The slots are 00:00, 06:00, 12:00 and 18:00 IST. Unlike a cron file, the schedule is code, so a merge deploys it. One periodic job doesn't need a queue. `deploy/crontab`, `deploy/run-engine.sh` and `deploy/logrotate` are removed in the same change.

- **Order.** The schedule must land after the new hiding rule. With today's rule of two missed runs, events would disappear after 12 hours.
- **Catching up.** Every deploy restarts the service. On start, it seeds missing sources and reads every enabled source without a successful run since the last slot. If nothing is due, it runs the closing steps, reports no failure and sleeps.
- **One run at a time.** A PostgreSQL advisory lock is held on its own connection for the whole run. It can't share the run's session: outside local Docker, that connection closes at the first commit and the lock goes with it. A new container waits for the lock, then marks abandoned runs as failed.
- **No open transaction during a request.** The deploy stops the engine before migrating. Otherwise a migration could wait on the engine while every page waits on the migration.
- **A hanging platform.** Five failed detail requests in a row end that source's run as failed, so one platform can't use up the whole slot.
- **Requests** stay one at a time, with the existing retries and an honest User-Agent under the new name.
- **Health check.** The loop refuses to start without `HEALTHCHECK_URL`, as `run-engine.sh` does today. It must be set on the server first, with its period changed from daily to 6 hours.
- **Alerts.** Today any failed source marks the whole run as failed. With more than 100 sources, one dead calendar would keep the alarm on and hide a real outage. The check reports failure when a run doesn't finish, or when every source of a platform failed in the last two runs. Single failing sources are marked in Mission Control.
- **Growth.** `ingest_runs` rows older than 90 days are deleted.

### When something fails

- **One source is down:** the others continue, and its events stay listed.
- **A platform changes its API:** that adapter fails, the error is recorded, and the alert fires after two failed runs. Its events stay listed.
- **A deploy interrupts a run:** the current source rolls back. It and the remaining sources run when the service starts again.
- **The database is down:** the API returns an error, and the site shows an error page, never "no events".

## 7. API

Routers stay thin, logic lives in `services/`, and every input is validated.

| Public endpoint | Purpose |
|---|---|
| `GET /events/sections` | The Explore page: each section with its total and first events |
| `GET /events` | Flat, filtered, paginated list. Used for "Show all" and the calendar |
| `GET /events/facets` | Filter options with counts |
| `GET /events/{slug}` | One event with all its platform links |
| `POST /events/{slug}/click` | Count an open or a tap on the official link |
| `POST /events/{slug}/report` | Report a problem |
| `POST /submissions` | Returns which of the three answers applies |
| `GET /communities` | UP-community sources and approved submissions, with event counts. The current site reads this address too, so its existing fields stay |
| `GET /places` | Slugs, names and coordinates |
| `GET /location` | City guessed from the caller's IP |
| `GET /status` | Last finished refresh and the next one |
| `GET /feeds/events.json`, `GET /feeds/events.ics` | JSON and calendar feeds |

| Admin endpoint | Purpose |
|---|---|
| `GET /admin/todo` | Counts and oldest item for the four lists |
| `GET /admin/events?visibility=held` | Events waiting for a city or for an organizer decision |
| `POST /admin/events` | Create an event |
| `PUT /admin/events/{id}` | Correct fields, or remove locks. Keeps returning the same shape as the admin list |
| `POST /admin/events/{id}/publish`, `/hide`, `/separate` | As named |
| `GET /admin/reports`, `POST /admin/reports/{id}/resolve` | Problems visitors reported |
| `GET /admin/platforms` | Platforms and a sample of their settings |
| `POST /admin/sources/{id}/pause`, `/block`, `/resume`, `/community` | As named. They change one setting, never the whole `config_json` |
| `POST /admin/sources/follow` | Follow the organizer behind a link |
| `GET /admin/rejections` | Recently rejected events, with reasons |

### One set of filters everywhere

A single `EventFilters` dependency serves the list, sections, facets and both feeds, so a filtered page and its calendar can't disagree:

`q` `city` `type` `when` `from` `to` `format` `registration` `cost` `audience` `topic` `platform` `popular` `community`

- Repeating a parameter means "either". Different parameters are combined with "and". `none` matches events where the value is not stated.
- **These names are permanent once v1.2 is live,** because they live on inside people's calendar subscriptions. Unknown values return an error, not an empty list.
- `when` is `today`, `weekend`, `week`, `month` or `tba`, worked out at request time, so shared links don't go stale. Days are IST, and an event matches if any part of it falls in the range.
- `format=in_person` and `format=online` both include hybrid events. `registration=open` means everything not closed.
- `platform` uses `platform_name`. `community` is not in the panel. The Communities page links to it, and it appears as a chip.
- **Facets.** The counts in a category ignore that category's own selection. Otherwise, choosing Kanpur would hide every other city. Selected options are always returned.

**Old parameters and endpoints** keep working until the new pages are live: everything the current site calls, including `mode`, `is_free`, `status`, `start_date`, `/events/past` and `/topics`. They are removed in issue 35. FastAPI ignores unknown parameters, so removing one too early shows wrong results instead of an error.

### Nearest first

The service works out the distance from `near` to every place in Python and sorts in SQL: closed last, section, distance, date, ID. `near` changes the order only, and is never part of a shared address.

### Guessing the city

`GET /location` looks up the address in a database file inside the API image (DB-IP City Lite, read with the `maxminddb` package). No outside service is called, so visitors' addresses never leave our server.

- **The browser calls it,** never the web server, which would send its own address. The response isn't cached.
- The chosen city is kept in a cookie, so the server can render the right sections on the next visit.
- The file is published monthly, and only the last two months were available when we checked. The image build tries this month, then last month, and **never fails** if both are missing. Without the file, the answer is "unknown" and the site starts with Lucknow.
- Its license requires a credit link in the footer.

"Use my location" runs entirely in the browser: it compares the device's position with `GET /places` and keeps only the place.

### Feeds

Today `events.json` is a plain list in the same shape as the events API, so any change to that API could break the tools that read the feed.

It becomes `{"version": 1, "generated_at": ..., "events": [...]}`. Each event has: `id`, `url`, `title`, `organizer`, `start_at`, `end_at`, `date_tba`, `city`, `city_slug`, `venue`, `mode`, `type`, `topics`, `is_popular`, `registration_status`, `registration_deadline`, `is_free`, `platform`, `links`, `published_at`, `updated_at`. `url` is our page. Ended events are left out. Within version 1, fields may be added but never renamed or removed. Bots use `id` and `published_at` to find new events.

The calendar feed changes too:

- The entry ID becomes the event's ID. Today it is the slug, which can be reused.
- Add the required `DTSTAMP`, write the organizer in a valid form, and use the event's own city. Today an event without a venue says "Lucknow".
- Events longer than 3 days appear on their first and last day.
- `robots.txt` blocks everything under `/api/`, and Google Calendar has refused such addresses. Allow `/api/v1/feeds/`, then test a real subscription.

**Tests:** nullable values, facet counts with a selection, and feeds compared with a saved example. The old test for calendar entry IDs changes with the code.

### Popular

The browser sends a random ID that it keeps in local storage. The server stores a hash of that ID and the event, so one person's clicks can't be linked across events. At the end of each run, `engine/popular.py` counts different visitors and applies the [Popular rule](product-spec.md#popular-tag). Clicks decide it, not platform registration numbers: only some platforms give those, and national events would always win. Fake clicks are possible. The rate limit slows them down, and only a tag is at stake.

## 8. Website

Next.js App Router. All API calls go through `apps/web/lib/api.ts` and `admin-api.ts`.

| Route | Page |
|---|---|
| `/` | Explore |
| `/events/[slug]` | Event page, rendered on the server |
| `/calendar`, `/communities`, `/submit`, `/about`, `/privacy` | As named |
| `/events`, `/topics` | Permanent redirect to `/`. Old filter names are translated: `mode=offline` to `format=in_person`, `is_free=true` to `cost=free` |
| `/city/[slug]` | Reserved for v1.3's search pages |
| `/mission-control` | Admin |

- **Two layouts.** Mission Control sits inside the public layout today and uses the same color names, so new tokens would restyle it. Issue F5 splits them and keeps the old colors for admin.
- **Design tokens.** Every color, font and radius is a CSS variable, with light and dark values from the prototype. Components contain no fixed colors.
- **Side panel.** Use Next.js intercepting routes. Back closes the panel, and a reload or shared link opens the full page. Issue F5 adds the slot this needs.
- **Filters** live in the URL, which is the only place they are stored.
- **Covers.** People recognise an event by its poster, so show `poster_url` when there is one, cropped on cards and in full on the event page. The drawn cover sits behind it, so a missing or broken poster needs no special handling. Load posters straight from the platform with a plain `<img loading="lazy">` and a fixed shape, `https` only. The image proxy in `next.config.js` is removed: limiting it to known hosts would mean editing it for every new platform.
- **More than 200 events.** The API returns 200 at most, and the sitemap and calendar read one page only. The calendar asks for one month at a time, and the sitemap reads every page.
- **Undated events.** The event page, search markup, calendar links and calendar page ignore `date_tba` today. That must be fixed **before** Hack2skill and the new Unstop dates land.
- **One name.** The site name lives in one constant. Today three different names are in use. **Don't rename** the GitHub repository, database, server paths or package names: the deploy depends on them, and visitors never see them.
- **Pull requests** include screenshots at 360, 768 and 1440 px, in light and dark.

## 9. Hosting and deploys

**Today** a push to `develop` deploys the dev server. Nothing deploys `main`, and the production Compose file has no website, no engine and no published port. The website is built when its container starts, so it is down during every deploy, and the check afterward only calls the API's `/health`. A broken site still counts as a successful deploy.

**In v1.2:**

- **Production runs on the same server as dev.** One Compose file serves both, with ports, project name and env file as variables. `docker-compose.prod.yml` is removed, and the environment tests that read it change.
- **Same PostgreSQL server, separate databases.** Every merge to `develop` migrates the dev database straight away. If production shared it, untested changes would reach the live site's data.
- **The website is built inside its image.** Public settings are fixed at build time, so each environment builds its own.
- **`main` deploys to production** after a manual approval in GitHub. CI also builds both images, so a broken Dockerfile fails the pull request.
- **The check after a deploy** loads `/` and `/api/v1/events?limit=1`.
- **Order:** build, stop the engine, migrate, start everything. To roll back, downgrade the database with the new image first, then deploy the old version.
- **Backups:** a nightly database dump, kept off the server, and one tested restore before launch.
- **Client address:** `FORWARDED_ALLOW_IPS` must be set in production and nginx must overwrite `X-Forwarded-For`. `docker/docker-compose.devserver.yml` and `deploy/nginx/` show how. Without it, all visitors share one rate limit and one guessed city.
- **Search engines:** the dev site blocks all crawling except the feeds, so it doesn't compete with the real one.
- **Settings:** the API gains the site's public address, which both feeds need.

Files for hosting we no longer use (`render.yaml`, the `vercel.json` files, `backend/requirements.txt`, Vercel Analytics) are removed.

## 10. Security and privacy

| Risk | Protection |
|---|---|
| Harmful content in event text | Descriptions are stored as plain text. Links must be `http` or `https`, including links an admin enters |
| Making our server fetch an arbitrary address | Adapters only call their own platform's hosts. Hosts in a config are checked against a fixed list. Submitted links are never fetched, except when an admin follows an organizer on a supported host |
| Abuse of public forms and counters | Per-IP rate limits, set high enough for a college where many students share one address |
| Unauthorized admin access | Every `/admin` route depends on `get_current_admin` |
| Our pages inside someone else's site | `frame-ancestors 'self'` everywhere. For its embeds, v1.3 then opens only `/embed` |
| Leaking internal data | Public responses and feeds use explicit schemas. CORS stays limited to our own site |
| Personal data | Attendee details that some platforms return are ignored. The app doesn't store IP addresses or exact locations. Server logs are kept for a limited time, stated on the privacy page |

## 11. Work plan

One issue is one pull request into `develop`, in one layer. The six foundation issues, F1 to F6, are the exception: they may cross layers, and they are merged in the order the table gives. The maintainers do F1, F2 and F4, because nearly everything builds on them. An issue can start once the issues it depends on are merged.

The numbers below, and wherever this document says "issue 20" or "F1", belong to this plan. They are not GitHub issue numbers.

| # | Issue | Layer | After |
|---|---|---|---|
| 1 | Contributor rules: README, CONTRIBUTING and AGENTS.md agree, no new migrations, screenshots | docs | – |
| 2 | Build the website in its image, better deploy check, image builds in CI | infra | – |
| **F1** | **All v1.2 columns and tables, nullable API fields, visibility filter, store rules** | db, backend, engine | – |
| **F2** | **Event shape, adapter contract, registry, settings migration, seeding, `http.post`, import by ID** | engine, backend | F1 |
| **F3** | **Places, `locate()`, wider rules, rejection examples** | engine | F2 |
| **F4** | **Dates, `recheck`, hiding, takeover, surviving bad rows** | engine | F2 |
| **F5** | **Design tokens, public and admin layouts, phone menu, side-panel slot, API types, framing rule** | frontend | F1, F6, final designs |
| **F6** | **Undated events on the current pages, robots** | frontend | F1 |
| 3 | Unstop | engine | F3, F4, F6 |
| 4 | Luma calendars and found organizers, with the starting list | engine | F3, F4 |
| 5 | Bevy hosts and UP chapters | engine | F3, F4 |
| 6 | FOSS United | engine | F3, F4 |
| 7 | Devfolio | engine | F3, F4 |
| 8 | Hack2skill | engine | F3, F4, F6 |
| 9 | Meetup, with the starting list | engine | F3, F4 |
| 10 | Type, topic and audience | engine | F3 |
| 11 | Loop, lock and alerts | engine | F4 |
| 12 | Engine service, cron files removed | infra | 2, 11 |
| 13 | Duplicates, with the links and redirect on the event page | engine, backend | 11 |
| 14 | Popular | engine | 13, 18 |
| 15 | Filters, list and facets | backend | F1 |
| 16 | Sections, nearest order, places | backend | F3, 15 |
| 17 | JSON and calendar feeds | backend | 15 |
| 18 | Clicks, taking reports, and status | backend | F1 |
| 19 | City from the IP address | backend, infra | F3 |
| 20 | Admin: held events, corrections, hide, separate, create, reports, to-do | backend | F1 |
| 21 | Admin: platforms, pause, block, community switch, rejections | backend | F3 |
| 22 | Submissions: the three answers, and follow | backend | 4, 5, 20, 21 |
| 23 | Communities endpoint | backend | F1 |
| 24 | Explore page | frontend | F5, 16 |
| 25 | Filter panel | frontend | 15, 24 |
| 26 | City picker and "Use my location" | frontend | 19, 24 |
| 27 | Event page and side panel | frontend | F5, 15, 18 |
| 28 | Calendar page and Subscribe | frontend | F5, 15, 17 |
| 29 | Communities page | frontend | F5, 23 |
| 30 | Submit, About and Privacy | frontend | F5, 22 |
| 31 | Mission Control: to-do, held events, corrections, reports | frontend | F5, 18, 20 |
| 32 | Mission Control: sources, organizers, submissions, rejections | frontend | F5, 21, 22 |
| 33 | Share images | frontend | 27 |
| 34 | Production deploy and backups | infra | 2, 12, public address |
| 35 | Remove old endpoints, columns, pages and hosting files; README | three issues: 35a backend, 35b frontend, 35c infra | all |

That is 43 issues for v1.2, plus about 15 for v1.3: sign-in (API, then pages), manual entry (API, then pages), click reports (API, then pages), city and topic pages, clash checker, embeds and badge, Discord bot, WhatsApp digest support, more platforms, and three for launch readiness: error tracking, dependency checks in CI, and a history of admin changes. The history comes with sign-in, when there is more than one admin. All three are done before the public launch.

v1.3 depends on these parts of v1.2, so they can't be cut to save time: `event_clicks`, `organizer_ref`, plain-text `visibility`, fixed place slugs with `/city/` reserved, the versioned JSON feed and the framing rule.

**Files that several issues change.** Merge these in order, not in parallel:

| File | Issues |
|---|---|
| `engine/run.py` | F2, F4, 4, 11, 13, 14 |
| `services/event_service.py` | F1, 13, 15, 16 |
| `services/admin_service.py` | F1, F2, 20, 21, 22 |
| `lib/api.ts` | F6, then F5, which adds all the types, so later issues only use them |
