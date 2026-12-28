// The shapes the server answers with, as web/webapp sends them. Imported through api.ts.

/** The background behind every page (ui/Sky.tsx draws them; the code says sky, the page says Background). */
export type SkyKind = "flow" | "field" | "waves" | "bloom" | "woven" | "garden";

export type Me = { app_name: string; username: string; has_password: boolean; version: string;
  /** The animated background chosen in Settings; absent from a server older than 0.33.0. */
  sky?: SkyKind;
  /** Record without asking (Settings); absent from a server older than 0.48.0. */
  auto_record?: boolean;
  /** Sign-in goes through Clerk here (no password to choose or change), and whether this account is one of
   * Clerk's; absent from a server older than 0.85.0, as the two below are. */
  clerk?: boolean; clerk_linked?: boolean;
  /** The listener's balance of minutes. */
  minutes?: number | null;
  /** One of the accounts HARMONICFITNESS_ADMINS names: the Admin page shows (the server checks again). */
  admin?: boolean };
/** The listener's level (novice when none is set), and the three to choose from as a listener would say each. */
export type LevelState = {
  level: Level; set: boolean; choices: { level: Level; said: string }[];
  /** The most sets of any one movement in a session (1 to most_sets, the engine's default when unset). */
  max_sets: number; most_sets: number;
};
export type Level = "novice" | "experienced" | "advanced";
/** What the sign-in page offers. `clerk`: the Clerk instance's publishable key where sign-in goes through Clerk,
 * else null (or absent) and the page shows its own username and password form. */
export type AuthInfo = { app_name: string; registration: boolean; version: string; clerk?: string | null };
/** A pack of minutes for sale, and a line of what happened to the balance (bought, used, given back). */
export type Pack = { id: string; minutes: number; cents: number };
type MinutesLine = { at: string; kind: string; minutes: number; what: string };
/** `can_buy`: whether packs are sold here. */
export type MinutesState = { minutes: number; can_buy: boolean; packs: Pack[]; history: MinutesLine[] };
export type DeviceLink = { url: string; expires_at: string };
export type Stage = { stage: string; [field: string]: unknown };
/** An MP3 the site keeps: a workout's has no expiry (`expires_at` null; five newer ones replace it), and `gone`
 *  marks one a conversation still names that's no longer kept. */
export type Audio = { id: string; name: string; expires_at: string | null; gone?: boolean };
/** `photos`: how many kit photos the listener's line carried; the photos themselves are never kept. */
export type ChatLine = { role: "user" | "agent"; text: string; audio?: Audio; photos?: number };
/** The plan the engine worked out from the draft's own segments (`get plan`), so its times add up. */
type PlanRow = { what: string; kind: "movement" | "rest" | "talk"; segments: number; seconds: number };
export type Plan = { rows: PlanRow[]; seconds: number };
/** `first`: no script has gone to a voice service yet, so the card says where it goes. `minutes` is the workout's
 * length and `charge` what recording it takes from the balance (0 for the free second take). */
export type Offer = { name: string; coach: string; service: string; plan?: Plan | null; first?: boolean;
  minutes?: number; charge?: number };
/** A workout for later: its time (UTC and the listener's), and once the check-in is done, its length; `due` once
 * it's scheduled (when the writing starts). */
export type Later = { at: string; local: string; due?: string; done?: boolean; minutes?: number; coach?: string };
export type Conversation = {
  id: number; state: "working" | "waiting" | "idle" | "failed" | "scheduled"; job_id: number | null;
  later?: Later | null;
  lines: ChatLine[];
  /** A priced recording waiting for the Record button. */
  offer?: Offer | null;
  /** The coach's last reply asked the listener something. */
  asked?: boolean;
  /** When it last changed (ISO); null only on a server from before it was sent. */
  updated_at: string | null;
};
export type When = { today: string; now: string };
/** What the first screen's sentence is filled in with (GET /api/start). */
export type StartCoach = { slug: string; name: string; first: string; service: string; service_name: string;
  ready: boolean; own: boolean; current: boolean;
  /** The page of the model that speaks, which "voiced by Qwen-Audio 3.1 TTS Flash" opens. */
  service_url?: string | null;
  /** For the gallery: how the coach sounds and talks, and whether a sample ships. */
  description?: string | null; tone?: string | null; sample?: boolean;
  /** Who makes the voices, where the service is a go-between: OpenRouter's "ElevenLabs". */
  powered_by?: string | null;
  /** A voice heard as a woman's ("f") or a man's ("m"), where it's known: the Coaches page's lines of names. */
  gender?: "f" | "m" | null };
/** The Admin page's books (GET /api/admin/books): dollars throughout; null where a cost isn't tracked. */
export type BooksDay = { day: string; sales: number; refunds: number; fees: number; write: number | null;
  voice: number | null; unattributed: number | null; fly: number | null };
export type Books = { days: number; from: string; to: string;
  money: { sales: number; refunds: number; net: number; fees: number; write: number | null; voice: number | null;
    voice_estimated: boolean; unattributed: number | null; fly: number | null; profit: number; margin: number | null;
    missing: string[]; costs_since: string | null; checked_since: string | null };
  fly: { monthly: number | null; lines: { what: string; monthly: number }[]; left_out: string[]; why: string | null };
  daily: BooksDay[];
  units: { packs: { id: string; minutes: number; price: number; per_minute: number; after_fee: number }[];
    minutes_sold: number; sales: number; per_minute_sold: number | null; minutes_recorded: number; recordings: number;
    minutes_given: number; cost_per_minute: number | null; write_per_recording: number | null;
    voice_per_minute: number | null };
  usage: { accounts: number; new_accounts: number; active: number; turns: number; talking: number; turn_days: number;
    payers: number; payers_ever: number; repeat_payers: number; recorders_ever: number; paid_share: number | null;
    recorded_share: number | null };
  listeners: { username: string; joined: string; balance: number; paid: number; bought: number; packs: number;
    recorded: number; recordings: number; cost: number | null; profit: number }[] };
/** A workout that made an MP3, as the cost audit sums it (GET /api/admin/costs/recent): dollars, newest first. */
export type CostRow = { conversation_id: number; recorded: string; began: string; mp3s: number; write: number;
  voice: number; total: number; requests: number; unreported: number; errors: number; tokens_in: number;
  tokens_out: number; searches: number; minutes: number };
/** The cost audit's invariants (GET /api/admin/costs/check): `problems` is empty when they hold. */
export type CostCheck = { days: number; items_since: string | null; problems: string[]; unclaimed: number | null;
  raised: { job_id: number; who: string; model: string; error: string; at: string }[] };
/** One workout itemized (GET /api/admin/costs/workout/{id}): a group per who asked in which phase, and each render. */
export type CostWorkout = { write: number; voice: number; total: number; voice_idle_upper: number | null;
  not_tracked: string[];
  groups: { kind: "write" | "voice"; who: string; phase: string | null; requests: number; tokens_in: number;
    tokens_cached: number; tokens_out: number; tokens_thinking: number; searches: number; seconds: number;
    usd: number; unreported: number; errors: number }[];
  renders: { build_id: string; who: string; busy_s: number; usd: number }[] };
export type StartKit = { id: string; label: string; preset: boolean };
type StartLimit = { area: string; side: string | null; level: "delicate" | "off-limits" };
export type StartInfo = { coaches: StartCoach[]; kits: StartKit[]; minutes: number; limits: StartLimit[];
  /** What the last workout was asked for: its goal, and its focus when it's one the request names. */
  last?: { goal: string; target?: string | null } | null; setup_quick: boolean;
  /** No level yet: the first screen asks the setup's first questions with the request. */
  new?: boolean };

/** A logged workout (GET /api/workouts), newest first. `ref` it by its build id, else its number. */
export type Rating = "positive" | "neutral" | "negative";
/** `exact`: as the render laid it out; else estimated from the script's planned seconds. `what` names a movement. */
export type Timeline = { exact: boolean; seconds: number; steps: { at: number; kind: "movement" | "rest" | "talk";
  part: "warm-up" | "work" | "cool-down"; what?: string }[] };
export type Workout = { n: number; date: string; minutes: number; kit: string; coach: string; format: string | null;
  movements: string[]; topics: string; build_id: string | null; feedback: string[]; rating: Rating | null;
  has_script: boolean;
  /** Where it was made: "web" for this site, else the computer's name; absent for an older one made on a computer. */
  built_on?: string | null;
  /** When each exercise comes in its MP3; absent or null when its files don't say. */
  timeline?: Timeline | null;
  /** Its MP3, while the site keeps it (the five newest workouts'). */
  audio?: Audio };

/** A computer linked to the account (GET /api/computers): `./harmonicfitness sync` signs in with its key, which the
 * site never shows again after linking. */
export type Computer = { id: string; name: string; created_at: string; last_seen_at: string | null; version: string | null };
