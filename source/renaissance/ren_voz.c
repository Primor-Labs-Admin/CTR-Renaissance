// CTR Renaissance - own voice of the secret driver (O Capivara Eletrica).
//
// The game knows him as N. Gin (ren_capivara.c). While he is the one racing, the
// yells and lines the game asks for N. Gin are answered with his own recordings:
// assets_hd/capivara/voz/<group>_<n>.wav (44100 Hz, mono, 16 bits), mixed on a channel
// of their own on top of the console's sound. The game's own timers are kept.

#define REN_VOICE_TAKES 8

enum RenVoiceGroup
{
	REN_VOICE_BOOST,
	REN_VOICE_PAIN,
	REN_VOICE_HIT,
	REN_VOICE_MINE,
	REN_VOICE_PASS,
	REN_VOICE_JUMP,
	REN_VOICE_CRASH,
	REN_VOICE_PICK,
	REN_VOICE_WIN,
	REN_VOICE_GROUPS
};

struct RenVoiceClip
{
	s16 *pcm;
	int frames;
};

global_variable struct
{
	int tried;
	struct RenVoiceClip clip[REN_VOICE_GROUPS][REN_VOICE_TAKES];
	int count[REN_VOICE_GROUPS];
	int last[REN_VOICE_GROUPS];
	u32 rng;
	// read by the audio thread, written under the output lock
	const s16 *pcm;
	int frames, pos, volume;
	int won; // the victory line of this race was already said
	int pickWait;
} s_voz = {.rng = 0x2545F491u};

internal void Ren_Voice_Load(void)
{
	local_persist const char *const name[REN_VOICE_GROUPS] = {"impulso", "dor", "acerto", "mina", "passa", "salto", "batida", "escolha", "vitoria"};
	int total = 0;
	if (s_voz.tried)
	{
		return;
	}
	s_voz.tried = 1;
	for (int g = 0; g < REN_VOICE_GROUPS; g++)
	{
		s_voz.last[g] = -1;
		for (int t = 0; t < REN_VOICE_TAKES; t++)
		{
			char rel[96], path[700];
			SDL_AudioSpec spec;
			Uint8 *data = NULL;
			Uint32 size = 0;
			snprintf(rel, sizeof(rel), "capivara/voz/%s_%d.wav", name[g], t + 1);
			Ren_Hd_AssetPath(path, sizeof(path), rel);
			if (!Ren_Hd_FileExists(path) || !SDL_LoadWAV(path, &spec, &data, &size))
			{
				break;
			}
			if (spec.format != SDL_AUDIO_S16LE || spec.channels != 1 || spec.freq != NATIVE_AUDIO_SAMPLE_RATE || size < 2)
			{
				REN_LOG("voice: %s is not 44100 Hz mono 16 bits\n", rel);
				SDL_free(data);
				break;
			}
			s_voz.clip[g][t].pcm = (s16 *)data;
			s_voz.clip[g][t].frames = (int)(size / 2);
			s_voz.count[g]++;
			total++;
		}
	}
	REN_LOG("voice: %d clip(s) of the secret driver\n", total);
}

// Starts one line of the group; returns its length in 1/60 s, 0 when there is none.
internal int Ren_Voice_Say(int group)
{
	int t;
	Ren_Voice_Load();
	if (s_voz.count[group] == 0)
	{
		return 0;
	}
	s_voz.rng = s_voz.rng * 1664525u + 1013904223u; // own dice: the game's stay as they are
	t = (int)((s_voz.rng >> 16) % (u32)s_voz.count[group]);
	if (t == s_voz.last[group])
	{
		t = (t + 1) % s_voz.count[group];
	}
	s_voz.last[group] = t;
	NativeAudio_LockOutput();
	s_voz.pcm = s_voz.clip[group][t].pcm;
	s_voz.frames = s_voz.clip[group][t].frames;
	s_voz.pos = 0;
	s_voz.volume = vol_Voice;
	NativeAudio_UnlockOutput();
	REN_LOG("voice: group %d line %d\n", group, t + 1);
	return s_voz.frames / (NATIVE_AUDIO_SAMPLE_RATE / 60) + 1;
}

// One output frame (called by the mixer, under its lock).
void Ren_Voice_Mix(int *left, int *right)
{
	if (s_voz.pcm != NULL)
	{
		const int s = s_voz.pcm[s_voz.pos] * s_voz.volume / 255 * 3 / 4;
		*left += s;
		*right += s;
		if (++s_voz.pos >= s_voz.frames)
		{
			s_voz.pcm = NULL;
		}
	}
}

// The game wants a short yell (kind 0 = boost, 1 = pain) from this character: 1 = answered here.
int Ren_Voice_Yell(int characterID, int kind)
{
	return characterID == REN_SET_CAPIVARA_BASE && Ren_Capivara_Active() && Ren_Voice_Say(kind == 0 ? REN_VOICE_BOOST : REN_VOICE_PAIN) > 0;
}

// The game starts a spoken line (Voiceline_RequestPlay's voiceID): its length in 1/60 s, 0 = let the game speak.
int Ren_Voice_Line(int characterID, int voiceID)
{
	int g;
	if (characterID != REN_SET_CAPIVARA_BASE || !Ren_Capivara_Active())
	{
		return 0;
	}
	if (voiceID >= 10 && voiceID <= 14)
	{
		g = REN_VOICE_HIT;
	}
	else if (voiceID == 15)
	{
		g = REN_VOICE_MINE;
	}
	else if (voiceID >= 21)
	{
		g = REN_VOICE_PASS;
	}
	else if (voiceID >= 16)
	{
		g = (voiceID == UI_JUMP_METER_LANDING_VOICELINE_ID) ? REN_VOICE_JUMP : REN_VOICE_BOOST;
	}
	else
	{
		g = (voiceID == 4 || voiceID == 5 || voiceID == 6) ? REN_VOICE_CRASH : REN_VOICE_PAIN;
	}
	return Ren_Voice_Say(g);
}

// Every game frame: the line of the driver selection and the one of a victory.
void Ren_Voice_FrameUpdate(void)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	const int shown = s_rsel.live && s_renGameFrame - s_rsel.submitFrame <= 1u && s_capi.shown;
	if (shown && s_voz.pickWait == 0)
	{
		Ren_Voice_Say(REN_VOICE_PICK);
	}
	s_voz.pickWait = shown ? 90 : (s_voz.pickWait > 0 ? s_voz.pickWait - 1 : 0); // again only after he left for a while
	if ((gGT->gameMode1 & END_OF_RACE) == 0)
	{
		s_voz.won = 0;
	}
	else if (!s_voz.won && Ren_Capivara_Active() && gGT->drivers[0] != NULL && gGT->levelID < MAIN_MENU_LEVEL)
	{
		s_voz.won = 1;
		if (gGT->drivers[0]->driverRank == 0)
		{
			Ren_Voice_Say(REN_VOICE_WIN);
		}
	}
}
