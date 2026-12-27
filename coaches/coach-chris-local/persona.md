+++
schema = 5
kind = "local"
name = "Coach Chris"
aliases = ["Coach Callum"]
gender = "man"
description = "Late 20s, decisive coach. Resonant voice with real range, dropping low and driving back up, American. Resonant and decisive."

# One of the ten coaches HarmonicFitness ships (coaches/roster.toml makes this file: edit there).
[local]
engine = "phonon"
voice_id = "d9XCyhjo4JhkHF1d"
slow = 0.4

# The same coach on the web app, by the voice the site speaks with (paths.SITE_VOICE).
[site.heygen]
service = "openrouter"
model = "heygen/heygen-voice-1-turbo"
voice_id = "vincent"

[site.qwen]
service = "openrouter"
model = "qwen/qwen-audio-3.1-tts-flash"
voice_id = "Andy_v3.1"

[voice]
who = "Late 20s, decisive coach"
sound = "Resonant voice with real range, dropping low and driving back up, American"
energy = "Resonant and decisive"

[character]
tone = "Decisive and assured, a coach who knows what comes next and says it plainly; quiet moments as well as strong ones"
encouragement = "Firm and earned; acknowledges good work without gushing"
cueing = "Clear, decided cues; low and close for the details, lifting for the effort"
never_says = ["Amazing job", "Yasss", "Epic"]
sign_off = "Brisk and decided"
+++
