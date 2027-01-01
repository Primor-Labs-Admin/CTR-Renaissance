#ifndef CTR_RENAISSANCE_H
#define CTR_RENAISSANCE_H

// CTR Renaissance - optional HD presentation layer.
// Everything here is presentation-only: it reads simulation state and never
// writes it. See renaissance/ for the implementation.

// The name of the game, in one place (window, log, configuration, credits).
#define REN_GAME_TITLE "Crash Team Racer Renaissance"

struct Instance;
struct InstDrawPerPlayer;
struct ScratchpadStruct;
int Ren_Collide_Sweep(struct ScratchpadStruct *sps);
struct PushBuffer;
struct Driver;
struct PlatformInputPadSnapshot;

enum RenMode
{
	REN_MODE_CLASSIC = 0,
	REN_MODE_HD = 1,
};

struct RenConfig
{
	int mode;           // persisted: REN_MODE_*
	int ssaa;           // persisted: supersampling factor of the HD render target (1..3)
	int anisotropy;     // persisted
	int lodBias;        // persisted: -2..+2 (negative = more detail)
	int shadows;        // persisted: contact shadow blob under HD kart
	int fullscreen;     // persisted
	int widescreen;     // persisted: 1 = real wide field of view, 0 = original 4:3 picture
	int windowW;        // persisted (0 = default)
	int windowH;
	// runtime-only (CLI)
	int headless;
	int turbo;
	int debugBoxes;
	int debugNoSkip;    // draw HD on top of classic (alignment debug)
	int forceLod;       // -1 = automatic
	int logModels;
	int devPartial;     // developer: show the HD kart even if the HD driver is missing
	int textureHalf;    // persisted: prefer the 2K texture set
	// persisted: graphics profile and independent feature switches
	int profile;        // REN_PROFILE_*
	int hdCharacters;
	int hdKarts;
	int hdEnvironment;
	int hdNpcs;
	int hdTextures;
	int hdSubpixel;     // sub-pixel vertices + perspective-correct textures on the track (HD)
	int hdLighting;
	int hdShadows;
	int hdParticles;
	int hdInterface;
	int cartoon;        // persisted: cartoon palette + cartoon shading for HD models
	int fps60;          // persisted: a picture half way between two game steps (picture only)
	int vsync;          // persisted: lock frame presentation to the display refresh (falls back to timer pacing)
};

enum
{
	REN_PROFILE_LOW,
	REN_PROFILE_MEDIUM,
	REN_PROFILE_HIGH,
	REN_PROFILE_ULTRA,
	REN_PROFILE_CUSTOM,
};

extern struct RenConfig g_ren;

// lifecycle
int Ren_ConfigureFromArgs(int argc, char **argv); // before Platform_Init; returns !=0 on fatal CLI error
void Ren_Init(void);                              // after GL context + PSX renderer init
void Ren_Shutdown(void);
void Ren_SaveConfig(void);
void Ren_ToggleMode(void);
int Ren_HdActive(void); // HD mode selected AND HD assets usable

// renderer integration
int Ren_GetPresentFramebuffer(void);
void Ren_Harness_DumpAudio(const s16 *pcm, int frames, int wanted);
void Ren_OnPresented(int fbo, int x, int y, int w, int h);
void Ren_DrawMarker(int markerIndex, int clipX, int clipY, int clipW, int clipH, int dispX, int dispY, int dispW, int dispH);
void Ren_FrameBegin(void);

// precise vertex side channel (platform/native_gte_core.c)
extern int g_renPreciseEnabled;
extern int g_renNearClipZ;
void Ren_SetCurrentBlock(const void *block);
void Ren_ClipRecordNote(const void *record);
void Ren_ClipRecordBegin(const void *record);
void Ren_ClipRecordsEnd(void);
extern const u8 *g_renHiddenBlocks;
extern const void *g_renHiddenBase;
extern int g_renHiddenCount;
extern int g_renHiddenStride; // HD: depth of the level renderer near clip (native_gpu.c)
void Ren_Precise_NextFrame(void);
void Ren_Precise_Tag(const void *xyAddr, unsigned int packedSxy);
int Ren_Precise_Lookup(const void *xyAddr, unsigned int packedSxy, float *dx, float *dy, float *z, int *cls);
extern int g_renPreciseClass;
extern float g_renPreciseScale; // depth scale of the vertices being tagged as a model (class 4)
extern const void *g_renSkyBegin, *g_renSkyEnd;
// environment look (set each frame by renaissance/ren_game.c, read by the PSX shaders)
extern float g_renEnvTime, g_renEnvYaw;
struct RenLook
{
	float fog[4]; // haze colour + strength
	float fogStart, fogEnd;
	float detail;
	float kartDark;
	float post[8]; // glow, contrast, vibrance, vignette, sharpen, warmth, exposure, black level
	float mat[3];  // detail strength per material: grass, sand, rock (set per track)
	float additive; // HD strength of additive PSX effects (1 = original)
};
extern struct RenLook g_renLook;

void NativeRenderer_SetSceneDepth(float nearZ, float farZ, int on);
int NativeRenderer_SceneDepthOn(void);
extern int g_renReplacedOn;
void Ren_Replaced_Clear(void);
void Ren_Replaced_Add(int x, int y, int z);
void Ren_Scene_FrameBegin(int level, int racing);
int Ren_Scene_Active(void);
void Ren_Scene_QueueViewport(void *pushBuffer, void *otSlot);
int Ren_Scene_DepthShared(void);

int Ren_TexPack_Lookup(int rawTpage, int clut, const u8 *const *uv, int n, float *map);
void Ren_Flag_Points(int column, int row, const unsigned int *packedXy); // three vertices just projected
void Ren_Flag_Quad(int column, int row, const void *xyAddr);
void Ren_Flag_End(void);
// The unused colour bytes of the packet say "checkered flag": ParsePrimitive never narrows it as HUD in widescreen.
#define Ren_Flag_Mark(poly)     ((poly)->pad1 = 0xF1, (poly)->pad2 = 0xA6)
#define Ren_Flag_IsMarked(poly) (((poly)->code & 0xFC) == 0x38 && (poly)->pad1 == 0xF1 && (poly)->pad2 == 0xA6)
void Ren_Precise_Xy(unsigned int packedSxy, float *x, float *y);
int Ren_Round_Begin(void); // the game's own models, rounded (renaissance/ren_round.c)
void Ren_Round_Triangle(const unsigned int *xy, const unsigned int *z, int flip, const void *prim, unsigned int sxy);
void Ren_Round_End(float depthScale);
int Ren_Round_Lookup(const void *prim, unsigned int sxy, const float **pts);
int Ren_TexPack_LookupIcon(int rawTpage, int clut, const unsigned char *const *uv, float *map);
void Ren_TexPack_DumpAll(void);
unsigned int Ren_TexPack_Array(void);
void Ren_TexPack_FrameBegin(int level);

// HD character selection, 1 player (renaissance/ren_select.c): draws from a snapshot of the menu
struct CharacterSelectMeta;
struct TransitionMeta;
struct Icon;
int Ren_Select_Active(void);
int Ren_Select_IconScale(void);
void Ren_Select_IconPos(const struct Icon *icon, int *x, int *y);
void Ren_Select_Submit(int cursorIcon, int chosen, int transitionFrame, int transitionLength, const struct TransitionMeta *offsets, int moveTimer, int moveFrames);

// HD menus (renaissance/ren_ui.c): the game hands over what it was about to draw
int Ren_Ui_Active(void);
void *Ren_Ui_MenuBegin(void); // NULL = draw the original
void Ren_Ui_MenuTitle(void *menu, const char *text);
void Ren_Ui_MenuRow(void *menu, const char *text, int gameY, int gameH, int selected, int locked);
void Ren_Ui_MenuBox(void *menu, int gx, int gy, int gw, int gh, int small);
void Ren_Ui_NextPanelHighlight(int style);
int Ren_Ui_Panel(int gx, int gy, int gw, int gh, u32 *ot);
int Ren_Ui_Backdrop(u32 *ot);
void Ren_Ui_StageBackdrop(void *otSlot);
int Ren_Ui_StageHides(const char *model);
u32 Ren_Ui_FlagColor(int shade, int dark);
void Ren_Ui_Footer(void);
void Ren_Ui_PauseCapture(void);
int Ren_Ui_PauseDraw(u32 *ot);
void Ren_Ui_TrackRow(const char *text, int x, int y, int w, int h, int selected);
int Ren_Ui_TrackColumnShift(void);
int Ren_Ui_TrackPreview(int level, int gameCentreX, int playing, int title);
int Ren_Ui_TrackPreviewBox(int level, int gx, int gy, int gw, int gh, int playing);
int Ren_Ui_OptionsBegin(const char *title); // 0 = draw the original
void Ren_Ui_OptionRow(const char *label, const char *value, int volume, int selected, int grey); // volume 0..255, -1 = no slider

void Ren_Splash_Present(void); // after the game presented a boot screen from VRAM
struct InstDrawPerPlayer;
int Ren_Cage_Stage(float *zNear, float *zFar); // opening (space, no clouds)
int Ren_Cage_TriangleHidden(const struct InstDrawPerPlayer *idpp, int tri);
void Ren_Splash_Cover(void);   // after any other picture: covers the old text while the crate loads
// HD race interface, 1 player (renaissance/ren_hud.c): the game's functions still run, their packets are dropped
struct UIMap;
int Ren_Hud_Active(void);
void Ren_Hud_Begin(void);
void Ren_Hud_End(void);
void Ren_Hud_MuteBegin(void);
void Ren_Hud_MuteEnd(void);
void Ren_Hud_Player(const struct Driver *d);
void Ren_Hud_Clock(const struct Driver *d);
int Ren_Hud_RankRow(int row, int finished);
int Ren_Hud_MapMarks(const struct UIMap *map);
int Ren_Hud_RankFace(int driver, int x, int y); // driver -1 = warp ball
int Ren_Hud_Text(const char *str, int len, int x, int y, int font, int flags);
void Ren_Hud_LimitClock(int left, int middle);
int Ren_Hud_Item(const struct Driver *d, int iconID, int count);
int Ren_Hud_Fly(const struct Driver *d, int x, int y, int left);
void Ren_Hud_Lock(int player, int x, int y, int dist, int ball, int white);
void Ren_Hud_HeadArrow(int player, int x, int y, int half, int team);
int Ren_Hud_Lights(int red1, int red2, int red3, int green, int y);
int Ren_Hud_FinalLap(int player, int left);
void Ren_Hud_Map(const struct Icon *top, const struct Icon *bottom, int x, int y);
void Ren_Hud_HubCounters(int relicX, int keyX, int trophyX, int gameY);
void Ren_Hud_Meter(const struct Driver *d);
int Ren_Hud_HidesModel(const struct Instance *inst);
void Ren_Hud_ShineBegin(const struct Driver *d); // the old shine behind the fruit and the item
void Ren_Hud_ShineEnd(const struct Driver *d);
void Ren_Ui_Hint(void);        // A / B reminder of the open menu

// menus: A (cross) confirms, B (circle) goes back; Enter and Backspace on the keyboard
unsigned int Ren_Input_MenuPad(int player, unsigned int tapped);
void Ren_Lang_Install(char ***strings, int count);
// 60 pictures per second (ren_quadros.c)
struct RenItem;
void Ren_Mid_NoteCamera(const void *pb, const struct RenItem *item, int x, int y);
const struct RenItem *Ren_Mid_Item(const struct RenItem *item);
int Ren_Mid_Begin(void);
void Ren_Mid_End(void);
void Ren_Mid_StepDone(void);
unsigned Ren_Mid_Step(void);
int Ren_Mid_Drawing(void);
void Ren_Mid_Uniforms(const int *loc);
void Platform_DrawStep(void *ot, void *drawEnv);
enum
{
	LNG_REN_EXIT_GAME = 0x300,
	LNG_REN_EXIT_CONFIRM,
	LNG_REN_END,
};
void Ren_ExitGame(void);

// video options menu (host overlay, renaissance/ren_menu.c)
int Ren_Menu_IsOpen(void);
int Ren_Menu_BlocksInput(void);
int Ren_Menu_HandleKey(int scancode, int down, int repeat);
int Ren_Menu_HandleGamepadButton(int button, int down);
void Ren_Menu_Action(int action);
void Ren_Menu_Draw(int fbo);

// widescreen (presentation only)
void Ren_TextSpan_Reset(const void *start, const void *end); // the drawing memory [start, end) is about to be reused
void Ren_TextSpan_Add(const void *start, const void *end, int x0, int x1); // one line of text, from x0 to x1
int Ren_TextSpan_Edge(const void *prim); // -1 not text, 0 left edge, 1 centre, 2 right edge
int Ren_Game_HudToEdges(void); // 1 player, racing, not paused: the HUD uses the whole width
extern int g_renFirstRun; // no renaissance.ini yet
float Ren_WideFactor(void); // horizontal squeeze of the 4:3 picture: 1 = off, 0.75 = 16:9
int Ren_WideWindowed(int rectW); // viewport is a small window inside a menu (keeps its 4:3 view, gets narrowed as a whole)
struct PushBuffer;
void Ren_Game_ApplyWidescreen(struct PushBuffer *pb);
void Ren_Game_UiScopeBegin(void); // emits the marker that starts the 2D HUD range of the frame

// game integration (read-only on game state)
int Ren_Game_TryReplaceInstance(struct Instance *inst, struct InstDrawPerPlayer *idpp, int playerIndex);
int Ren_Game_ShouldSkipTires(struct Driver *driver, struct Instance *inst);
struct Particle;
void Ren_Game_ParticleCreated(struct Particle *p);
void Ren_Game_ExhaustEmitted(struct Particle *p, struct Instance *inst, int posX, int posY, int posZ);
int Ren_Game_ParticleDrawOffset(const struct Particle *p, int *dx, int *dy, int *dz);
int Ren_Game_InstanceDrawOffset(struct Instance *inst, int *dx, int *dy, int *dz);
void Ren_Game_FrameBegin(void);
// the secret driver (renaissance/ren_capivara.c)
#define REN_CAPI_UNLOCK_BIT 62 // of gameSave.progress.unlocks; the game stops at 36
int Ren_Capivara_Active(void);
void Ren_Capivara_Choose(void);
int Ren_Capivara_OwnsIcon(int icon);
int Ren_Capivara_MenuIcon(int icon);
void Ren_Capivara_FrameUpdate(void);
// his own voice (renaissance/ren_voz.c)
void Ren_Voice_Mix(int *left, int *right);
int Ren_Voice_Yell(int characterID, int kind);
int Ren_Voice_Line(int characterID, int voiceID);
void Ren_Voice_FrameUpdate(void);
void Ren_Game_PrepareDrivers(void); // loads the HD drivers of the coming race
int Ren_Game_RecordLevel(void);
int Ren_Game_SkipPodiumForBoss(void); // -1 outside a preview recording
void Ren_RegisterGpuLinks(void);

// harness
int Ren_Harness_TurboTiming(void);
void Ren_Harness_OnVBlankInput(struct PlatformInputPadSnapshot *pads, int padCount);
int Ren_Harness_WantsInputOverride(void);

#endif
