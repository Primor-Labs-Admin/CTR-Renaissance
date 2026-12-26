#include <platform.h>

#include <macros.h>

#include "platform/native_audio.h"
#include "platform/native_glad.h"
#include "platform/native_gpu.h"
#include "platform/native_input.h"
#include "platform/native_log.h"
#include "platform/native_path.h"
#include "platform/native_perf.h"
#include "platform/native_renderer.h"
#include "platform/native_replay_scheduler.h"
#include "platform/native_savestate.h"

#include <SDL3/SDL.h>
#include "platform/renaissance.h"
#include <SDL3/SDL_main.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

int Native_DisplaySyncSwapInterval(void);
internal void Native_DisplaySyncOnSwap(void);

#if defined(_WIN32)
#include "platform/native_win32.h"
#else
#include <errno.h>
#include <sys/stat.h>
#endif

SDL_Window *g_window = NULL;
int g_dbg_polygonSelected = 0;

extern int g_cfg_bilinearFiltering;
extern int g_dbg_emulatorPaused;
extern int g_dbg_texturelessMode;
extern int g_dbg_wireframeMode;
extern int g_windowHeight;
extern int g_windowWidth;

#define HOST_ALT_LEFT  (1 << 0)
#define HOST_ALT_RIGHT (1 << 1)
global_variable int s_hostAltKeyState = 0;
global_variable int s_platformInitialized = 0;
global_variable int s_platformBeginScene = 0;
global_variable int s_pinnedVramDisplayFrames = 0;
global_variable int s_pinnedVramDisplayCustomRect = 0;
global_variable int s_pinnedVramDisplayX = 0;
global_variable int s_pinnedVramDisplayY = 0;
global_variable int s_pinnedVramDisplayW = 0;
global_variable int s_pinnedVramDisplayH = 0;
#define NATIVE_FPS_REPORT_FRAME_WINDOW 2000
global_variable int s_fpsFrameCount = 0;
global_variable u64 s_fpsLastCounter = 0;

internal void Platform_CalcFPS(void)
{
#if defined(CTR_INTERNAL)
	const u64 freq = SDL_GetPerformanceFrequency();
	const u64 now = SDL_GetPerformanceCounter();

	if (freq == 0)
	{
		return;
	}

	if (s_fpsLastCounter == 0)
	{
		s_fpsLastCounter = now;
		s_fpsFrameCount = 0;
		return;
	}

	s_fpsFrameCount++;
	if (s_fpsFrameCount < NATIVE_FPS_REPORT_FRAME_WINDOW)
	{
		return;
	}

	if (now > s_fpsLastCounter)
	{
		const f64 elapsedSeconds = (f64)(now - s_fpsLastCounter) / (f64)freq;
		const f64 fps = (f64)s_fpsFrameCount / elapsedSeconds;

		Platform_Log("[CTR Native] FPS: %.2f (last %d frames)\n", fps, s_fpsFrameCount);
	}

	s_fpsFrameCount = 0;
	s_fpsLastCounter = now;
#endif
}

internal void Platform_GetWindowName(const char *appName, char *buffer, size_t bufferSize)
{
#ifdef CTR_INTERNAL
	snprintf(buffer, bufferSize, "%s | Internal", appName);
#else
	snprintf(buffer, bufferSize, "%s", appName);
#endif
}

internal void Platform_HandleWindowResize(int width, int height)
{
	g_windowWidth = width;
	g_windowHeight = height;
	NativeRenderer_ResetDevice();
}

internal void Platform_UpdateCursorVisibility(void)
{
	if (g_window == NULL)
	{
		return;
	}

	if ((SDL_GetWindowFlags(g_window) & SDL_WINDOW_FULLSCREEN) != 0)
	{
		SDL_HideCursor();
	}
	else
	{
		SDL_ShowCursor();
	}
}

internal void Platform_HandleFullscreenToggle(void)
{
	int fullscreen = (SDL_GetWindowFlags(g_window) & SDL_WINDOW_FULLSCREEN) != 0;

	SDL_SetWindowFullscreen(g_window, fullscreen == 0);
	g_ren.fullscreen = (fullscreen == 0);
	Ren_SaveConfig();
	SDL_GetWindowSize(g_window, &g_windowWidth, &g_windowHeight);
	Platform_UpdateCursorVisibility();
	NativeRenderer_ResetDevice();
}

// NOTE(renaissance): window mode changes requested by the video menu.
// fullscreen: 1 / 0, or -1 to keep the current mode and only refresh the layout.
internal void Native_DisplaySyncRestart(void);

void Platform_GetDesktopSize(int *width, int *height)
{
	const SDL_DisplayMode *mode = (g_window != NULL) ? SDL_GetDesktopDisplayMode(SDL_GetDisplayForWindow(g_window)) : NULL;
	*width = (mode != NULL) ? mode->w : 0;
	*height = (mode != NULL) ? mode->h : 0;
}

void Platform_ApplyWindowMode(int width, int height, int fullscreen)
{
	if (g_window == NULL)
	{
		return;
	}
	if (fullscreen >= 0)
	{
		const int isFullscreen = (SDL_GetWindowFlags(g_window) & SDL_WINDOW_FULLSCREEN) != 0;
		if (fullscreen != isFullscreen)
		{
			SDL_SetWindowFullscreen(g_window, fullscreen != 0);
			SDL_SyncWindow(g_window);
		}
		if (!fullscreen && width > 0 && height > 0)
		{
			SDL_SetWindowSize(g_window, width, height);
			SDL_SetWindowPosition(g_window, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED);
			SDL_SyncWindow(g_window);
		}
	}
	SDL_GetWindowSize(g_window, &g_windowWidth, &g_windowHeight);
	printf("[Renaissance] janela: pedido %dx%d tela_cheia=%d -> %dx%d flags=%08llx\n", width, height, fullscreen, g_windowWidth, g_windowHeight,
	       (unsigned long long)SDL_GetWindowFlags(g_window));
	Platform_UpdateCursorVisibility();
	NativeRenderer_ResetDevice();
	Native_DisplaySyncRestart();
}

internal void Platform_UpdateHostAltKeyState(const s32 key, const s8 down)
{
	s32 altKeyBit = 0;

	if (key == SDL_SCANCODE_LALT)
	{
		altKeyBit = HOST_ALT_LEFT;
	}
	else if (key == SDL_SCANCODE_RALT)
	{
		altKeyBit = HOST_ALT_RIGHT;
	}

	if (altKeyBit == 0)
	{
		return;
	}

	if (down != 0)
	{
		s_hostAltKeyState |= altKeyBit;
	}
	else
	{
		s_hostAltKeyState &= ~altKeyBit;
	}
}

#if defined(CTR_INTERNAL)
internal void Platform_TakeScreenshot(void)
{
	u8 *pixels = (u8 *)malloc(g_windowWidth * g_windowHeight * 4);

	glReadPixels(0, 0, g_windowWidth, g_windowHeight, GL_BGRA, GL_UNSIGNED_BYTE, pixels);

	SDL_Surface *surface = SDL_CreateSurfaceFrom(g_windowWidth, g_windowHeight, SDL_PIXELFORMAT_BGRA8888, pixels, g_windowWidth * 4);

	SDL_SaveBMP(surface, "SCREENSHOT.BMP");
	SDL_DestroySurface(surface);

	free(pixels);
}
#endif

internal void Platform_HandleKey(int key, char down)
{
	if (down == 0)
	{
		SubmitName_UseKeyboard(0);
	}
	else
	{
		SubmitName_UseKeyboard(key);
	}

#ifdef CTR_INTERNAL
	if (!down)
	{
		switch (key)
		{
		case SDL_SCANCODE_F1:
			g_dbg_wireframeMode ^= 1;
			Platform_LogWarn("[CTR Native] wireframe mode: %d\n", g_dbg_wireframeMode);
			break;

		case SDL_SCANCODE_F2:
			g_dbg_texturelessMode ^= 1;
			Platform_LogWarn("[CTR Native] textureless mode: %d\n", g_dbg_texturelessMode);
			break;
		case SDL_SCANCODE_UP:
		case SDL_SCANCODE_DOWN:
			if (g_dbg_emulatorPaused)
			{
				g_dbg_polygonSelected += (key == SDL_SCANCODE_UP) ? 3 : -3;
			}
			break;
		case SDL_SCANCODE_F9:
			if (NativeReplayScheduler_RequestStart() != 0)
			{
				break;
			}
			break;
		case SDL_SCANCODE_F10:
			NativeReplayScheduler_RequestStop();
			break;
		case SDL_SCANCODE_F7:
			Platform_LogWarn("[CTR Native] saving VRAM.TGA\n");
			NativeRenderer_SaveVRAM("VRAM.TGA", 0, 0, VRAM_WIDTH, VRAM_HEIGHT, 1);
			break;
		case SDL_SCANCODE_F12:
			Platform_LogWarn("[CTR Native] Saving screenshot...\n");
			Platform_TakeScreenshot();
			break;
		case SDL_SCANCODE_F3:
			g_cfg_bilinearFiltering ^= 1;
			Platform_LogWarn("[CTR Native] filtering mode: %d\n", g_cfg_bilinearFiltering);
			break;
		case SDL_SCANCODE_F5:
			NativeSaveState_RequestSave();
			break;
		case SDL_SCANCODE_F8:
			NativeSaveState_RequestLoad();
			break;
		}
	}
#endif
}

void Platform_Init(const char *title, int width, int height)
{
	char windowName[128];

	Platform_LogInit(title);
	Platform_GetWindowName(title, windowName, sizeof(windowName));

	Platform_Log("[CTR Native] Initialising platform\n");

	if (SDL_Init(SDL_INIT_VIDEO) == 0)
	{
		Platform_LogError("[CTR Native] Failed to initialise SDL\n");
		Platform_LogShutdown();
		return;
	}

	s_platformInitialized = 1;

	if ((g_ren.windowW > 0) && (g_ren.windowH > 0))
	{
		width = g_ren.windowW;
		height = g_ren.windowH;
	}

	if (!NativeRenderer_InitialiseRender(windowName, width, height, g_ren.fullscreen && !g_ren.headless))
	{
		Platform_LogError("[CTR Native] Failed to initialise window\n");
		Platform_Shutdown();
		return;
	}

	if (!g_ren.headless)
	{
		// The window manager may give another size (full screen): draw for the real one from the first frame.
		SDL_SyncWindow(g_window);
		SDL_GetWindowSize(g_window, &g_windowWidth, &g_windowHeight);
		NativeRenderer_ResetDevice();
	}
	Platform_Log("[Renaissance] janela: %dx%d, widescreen=%d, aproveitamento horizontal=%.3f\n", g_windowWidth, g_windowHeight, g_ren.widescreen, Ren_WideFactor());

	if (!NativeRenderer_InitialisePSX())
	{
		Platform_LogError("[CTR Native] Failed to initialise PSX renderer state\n");
		Platform_Shutdown();
		return;
	}

	Ren_Init();
	if (g_renFirstRun)
	{
		Ren_SaveConfig(); // the player finds the file to edit from the first run
	}
	atexit(Platform_Shutdown);
	Platform_UpdateCursorVisibility();
	Platform_InputInit();
}

void Platform_Shutdown(void)
{
	if (s_platformInitialized == 0)
	{
		return;
	}

	s_platformInitialized = 0;
#if defined(CTR_INTERNAL)
	NativeRenderer_FinishGpuMeasurements();
	NativePerf_Shutdown();
	NativeReplayScheduler_Shutdown();
#endif
	Platform_InputShutdown();
	NativeAudio_Shutdown();
	Ren_Shutdown();
	NativeRenderer_Shutdown();

	if (g_window != NULL)
	{
		SDL_DestroyWindow(g_window);
		g_window = NULL;
	}

	SDL_Quit();

	Platform_LogShutdown();
}

void Platform_BeginFrame(void)
{
	// NOTE(aalhendi): Normal rendering begins from DrawOTag after the current
	// draw env is installed. Starting a host scene here clears the previous env
	// and can force the host GL driver to block before the retail render-submit path.
}

global_variable int s_midShown;     // half-way picture of this step already shown
global_variable int s_swapAtVBlank; // finished picture waiting in the back buffer
internal void Platform_SwapPending(void);

int Platform_BeginScene(void)
{
	if (s_platformBeginScene)
	{
		return 0;
	}

	NativePerf_BeginScope(NATIVE_PERF_BUCKET_PLATFORM_BEGIN_SCENE);
	// NOTE(aalhendi): CTR already throttles through the retail VSync/draw-sync
	// path. Do not add a second SDL swap wait; some GL drivers charge that wait
	// to the next frame's first clear instead of SDL_GL_SwapWindow.
	NativeRenderer_UpdateSwapIntervalState(Native_DisplaySyncSwapInterval()); // NOTE(renaissance): 1 only when locked to the display

	NativeRenderer_BeginScene();

	if (activeDrawEnv.isbg)
	{
		const RECT16 clipenv = activeDrawEnv.clip;
		const u8 r = activeDrawEnv.r0;
		const u8 g = activeDrawEnv.g0;
		const u8 b = activeDrawEnv.b0;

		NativeRenderer_Clear(clipenv.x, clipenv.y, clipenv.w, clipenv.h, r, g, b);
	}

	s_platformBeginScene = 1;

	Platform_LogFlush();

	NativePerf_EndScope(NATIVE_PERF_BUCKET_PLATFORM_BEGIN_SCENE);
	return 1;
}

void Platform_EndScene(void)
{
	if (!s_platformBeginScene)
	{
		return;
	}

	NativePerf_BeginScope(NATIVE_PERF_BUCKET_PLATFORM_END_SCENE);
	s_platformBeginScene = 0;

	NativeRenderer_EndScene();

	if (s_pinnedVramDisplayFrames > 0)
	{
		if (s_pinnedVramDisplayCustomRect)
		{
			NativeRenderer_PresentVRAMRect(s_pinnedVramDisplayX, s_pinnedVramDisplayY, s_pinnedVramDisplayW, s_pinnedVramDisplayH);
		}
		else
		{
			NativeRenderer_PresentVRAMDisplay();
		}
		NativeRenderer_EndGpuFrame();
		NativeRenderer_SwapWindow();
		s_pinnedVramDisplayFrames--;
		if (s_pinnedVramDisplayFrames <= 0)
		{
			s_pinnedVramDisplayCustomRect = 0;
		}
		NativePerf_EndScope(NATIVE_PERF_BUCKET_PLATFORM_END_SCENE);
		return;
	}

	// NOTE(aalhendi): Keep the displayed VRAM region current for screen-copy
	// effects without forcing a CPU readback.
	NativeRenderer_StoreFrameBuffer(activeDispEnv.disp.x, activeDispEnv.disp.y, activeDispEnv.disp.w, activeDispEnv.disp.h);
	if (NativeRenderer_MainTargetIsHd())
	{
		// NOTE(renaissance): VRAM keeps its PSX-sized copy for game logic;
		// the screen gets the high-resolution target.
		NativeRenderer_PresentMainTarget();
	}
	else
	{
		NativeRenderer_PresentVRAMRect(activeDispEnv.disp.x, activeDispEnv.disp.y, activeDispEnv.disp.w, activeDispEnv.disp.h);
	}
	NativeRenderer_EndGpuFrame();
	if (s_midShown)
	{
		// the half-way picture is on the screen: this one is ready and goes at the next VBlank
		s_midShown = 0;
		s_swapAtVBlank = 1;
		glFlush();
	}
	else
	{
		Native_DisplaySyncOnSwap();
		NativeRenderer_SwapWindow();
	}
	Ren_Mid_StepDone();
	NativePerf_EndScope(NATIVE_PERF_BUCKET_PLATFORM_END_SCENE);
}

// NOTE(renaissance): draws the ordering table of one game step, twice with 60 pictures per second.
void Platform_DrawStep(void *ot, void *drawEnv)
{
	Platform_SwapPending();
	if (Ren_Mid_Begin())
	{
		DrawOTag(ot);
		NativeRenderer_EndScene();
		NativeRenderer_PresentMainTarget();
		NativeRenderer_EndGpuFrame();
		Native_DisplaySyncOnSwap();
		NativeRenderer_SwapWindow();
		Ren_Mid_End();
		s_midShown = 1;
		s_platformBeginScene = 0;
		PutDrawEnv((DRAWENV *)drawEnv);
	}
	DrawOTag(ot);
}

internal void Platform_SwapPending(void)
{
	if (s_swapAtVBlank)
	{
		s_swapAtVBlank = 0;
		NativeRenderer_SwapWindow();
	}
}

// NOTE(aalhendi): Frame timing is handled by VSync() in the platform layer,
// matching PS1 hardware behavior. Platform_EndFrame only does buffer swap + FPS.
void Platform_EndFrame(void)
{
	NativePerf_BeginScope(NATIVE_PERF_BUCKET_PLATFORM_END_FRAME);
	Platform_EndScene();
	Platform_CalcFPS();
	NativePerf_EndScope(NATIVE_PERF_BUCKET_PLATFORM_END_FRAME);
}

void Platform_PresentVRAMDisplay(void)
{
	Platform_PinVRAMDisplayFrames(1);
	Platform_BeginScene();
	Platform_EndFrame();
}

void Platform_PinVRAMDisplayFrames(int frameCount)
{
	if (frameCount > s_pinnedVramDisplayFrames)
	{
		s_pinnedVramDisplayFrames = frameCount;
		s_pinnedVramDisplayCustomRect = 0;
	}
}

void Platform_PinVRAMDisplayRect(int x, int y, int w, int h, int frameCount)
{
	if ((frameCount <= 0) || (w <= 0) || (h <= 0))
	{
		return;
	}

	s_pinnedVramDisplayX = x;
	s_pinnedVramDisplayY = y;
	s_pinnedVramDisplayW = w;
	s_pinnedVramDisplayH = h;
	s_pinnedVramDisplayFrames = frameCount;
	s_pinnedVramDisplayCustomRect = 1;
}

internal void Platform_PollHostEventsOnce(void);

// NOTE(renaissance): while the video options are open in an interactive run the
// game is held still: only host events and the menu overlay keep going.
void Platform_PollHostEvents(void)
{
	local_persist int inMenuLoop;

	Platform_PollHostEventsOnce();
	if (inMenuLoop || g_ren.headless || !Ren_Menu_IsOpen())
	{
		return;
	}
	inMenuLoop = 1;
	Platform_SwapPending();
	while (Ren_Menu_IsOpen())
	{
		// test hook: REN_MENU_AUTOCLOSE=N closes the menu after N held frames
		local_persist int heldFrames;
		if (getenv("REN_MENU_AUTOCLOSE") != NULL && ++heldFrames >= atoi(getenv("REN_MENU_AUTOCLOSE")))
		{
			heldFrames = 0;
			Ren_Menu_Action(6);
			break;
		}
		if (NativeRenderer_MainTargetIsHd())
		{
			NativeRenderer_PresentMainTarget();
		}
		else
		{
			NativeRenderer_PresentVRAMRect(activeDispEnv.disp.x, activeDispEnv.disp.y, activeDispEnv.disp.w, activeDispEnv.disp.h);
		}
		NativeRenderer_SwapWindow();
		SDL_Delay(12);
		Platform_PollHostEventsOnce();
	}
	inMenuLoop = 0;
	Native_DisplaySyncRestart();
}

internal void Platform_PollHostEventsOnce(void)
{
	SDL_Event event;

	while (SDL_PollEvent(&event))
	{
		switch (event.type)
		{
		case SDL_EVENT_GAMEPAD_ADDED:
			Platform_InputControllerAdded(event.gdevice.which);
			break;
		case SDL_EVENT_GAMEPAD_REMOVED:
			Platform_InputControllerRemoved(event.gdevice.which);
			break;
		case SDL_EVENT_QUIT:
			exit(0);
			break;
		case SDL_EVENT_GAMEPAD_BUTTON_DOWN:
		case SDL_EVENT_GAMEPAD_BUTTON_UP:
			Ren_Menu_HandleGamepadButton(event.gbutton.button, event.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN);
			break;
		case SDL_EVENT_WINDOW_RESIZED:
			Platform_HandleWindowResize(event.window.data1, event.window.data2);
			break;
		case SDL_EVENT_WINDOW_ENTER_FULLSCREEN:
		case SDL_EVENT_WINDOW_LEAVE_FULLSCREEN:
			Platform_UpdateCursorVisibility();
			break;
		case SDL_EVENT_WINDOW_CLOSE_REQUESTED:
			exit(0);
			break;
		case SDL_EVENT_KEY_DOWN:
		case SDL_EVENT_KEY_UP:
		{
			int key = event.key.scancode;
			char down = (event.type == SDL_EVENT_KEY_UP) ? 0 : 1;

			Platform_UpdateHostAltKeyState(key, down);

			// NOTE(renaissance): Esc opens the video options; while open it owns the keyboard.
			if (Ren_Menu_HandleKey(key, down, event.key.repeat != 0))
			{
				break;
			}

			if (key == SDL_SCANCODE_TAB)
			{
				// NOTE(renaissance): CLASSIC <-> RENAISSANCE HD.
				if ((down != 0) && (event.key.repeat == 0))
				{
					Ren_ToggleMode();
				}
				break;
			}

			if (key == SDL_SCANCODE_F11)
			{
				if ((down != 0) && (event.key.repeat == 0))
				{
					Platform_HandleFullscreenToggle();
				}
				break;
			}

			if (key == SDL_SCANCODE_RETURN)
			{
				if ((s_hostAltKeyState != 0) && (down != 0) && (event.key.repeat == 0))
				{
					Platform_HandleFullscreenToggle();
				}
				break;
			}

			if (key == SDL_SCANCODE_RSHIFT)
			{
				key = SDL_SCANCODE_LSHIFT;
			}
			else if (key == SDL_SCANCODE_RCTRL)
			{
				key = SDL_SCANCODE_LCTRL;
			}
			else if (key == SDL_SCANCODE_RALT)
			{
				key = SDL_SCANCODE_LALT;
			}

			if ((key == SDL_SCANCODE_F4) && (down == 0))
			{
#ifdef CTR_INTERNAL
				Platform_LogWarn("[CTR Native] Keyboard assigned to player %d\n", Platform_InputCycleKeyboardController());
#endif
				break;
			}

			if ((key == SDL_SCANCODE_F6) && (down == 0))
			{
#ifdef CTR_INTERNAL
				int player = Platform_InputCycleGamepadController();
				if (player == 0)
				{
					Platform_LogWarn("[CTR Native] No gamepad connected\n");
				}
				else
				{
					Platform_LogWarn("[CTR Native] Gamepad assigned to player %d\n", player);
				}
#endif
				break;
			}

			Platform_HandleKey(key, down);
			break;
		}
		}
	}
}

int Platform_PollInput(void)
{
	Platform_PollHostEvents();
	Platform_InputUpdate();
	return 1;
}

int NikoGetEnterKey(void)
{
	const bool *kb = SDL_GetKeyboardState(NULL);
	return (kb && kb[SDL_SCANCODE_RETURN]) ? 1 : 0;
}

// NOTE(aalhendi): VSyncCallback uses the PSX facade, but native owns the VBlank
// clock that emits the registered callback.
// NOTE(aalhendi): Native paces VBlank from PS1 NTSC video timing instead of
// rounded 60Hz. PSX-SPX lists NTSC as 263 scanlines/frame and about 3413 video
// cycles/scanline. With the NTSC GPU clock used here, this is ~59.817Hz, making
// VSync(2) roughly 29.909 FPS. This affects host wall pacing; game state still
// advances from emitted VBlank counts and retail RCNT1 ticks.
#define NATIVE_VBLANK_GPU_CYCLES 897619ull // 3413 * 263
#define NATIVE_GPU_CLOCK_HZ      53693175ull
#define NATIVE_VSYNC_CATCHUP_MAX 8
// NOTE(aalhendi): SDL_DelayPrecise handles most of the wait; the final window
// spins against SDL's performance counter so pacing follows the VBlank target.
#define NATIVE_VSYNC_SPIN_US     200

global_variable u64 s_nextVBlankCounter = 0;
global_variable u64 s_vblankRemainder = 0;
global_variable int s_nativeVBlankCount = 0;

internal u64 Native_CounterFromMicroseconds(u64 freq, u64 microseconds)
{
	return (freq * microseconds) / 1000000;
}

// ---------------------------------------------------------------------------
// NOTE(renaissance): display-locked pacing.
// The PS1 clock gives 29.909 game frames per second. On a 60.00 Hz display
// that drifts against the refresh: every ~5.4 s one frame stays on screen for
// three refreshes instead of two (a visible hitch), and around that moment
// frames alternate between one and three refreshes. With "vsync = 1" each
// VBlank target is moved onto the real display vblank (read through
// GLX_OML_sync_control), a small lead before it, so every game frame is shown
// for exactly the same number of refreshes. Game speed changes by the ratio
// display/59.817 Hz (+0.3% at 60 Hz). The simulation itself is untouched: it
// still advances by emitted VBlanks. Anything unsupported (Wayland/EGL, other
// refresh rates, hidden window) keeps the original timer pacing.
// ---------------------------------------------------------------------------
#if defined(__linux__)
#include <time.h>
typedef int (*NativeGetSyncValuesFn)(void *dpy, unsigned long drawable, s64 *ust, s64 *msc, s64 *sbc);

global_variable int s_syncState = 0; // 0 = not tried, 1 = locked to display, -1 = timer pacing
global_variable NativeGetSyncValuesFn s_syncGet;
global_variable void *s_syncDisplay;
global_variable unsigned long s_syncDrawable;
global_variable double s_syncPeriodUs;   // one display refresh
global_variable int s_syncRefreshPerVBlank; // display refreshes per game VBlank (1 at 60 Hz, 2 at 120 Hz...)
global_variable s64 s_syncUst0, s_syncMsc0;
global_variable double s_syncLeadUs = 4000.0; // how long before the display vblank a game VBlank fires
global_variable u64 s_syncLastVSyncReturn;
global_variable int s_syncFailures;
global_variable FILE *s_syncLog;

internal s64 Native_MonotonicUs(void)
{
	// declared here: the build is strict C (no POSIX feature macro); 1 = CLOCK_MONOTONIC on Linux
	extern int clock_gettime(int clockId, struct timespec *ts);
	struct timespec ts;
	clock_gettime(1, &ts);
	return (s64)ts.tv_sec * 1000000 + ts.tv_nsec / 1000;
}

internal void Native_DisplaySyncDisable(const char *why)
{
	if (s_syncState == 1)
	{
		printf("[Renaissance] vsync: desligado (%s); ritmo pelo relogio original\n", why);
	}
	s_syncState = -1;
}

internal void Native_DisplaySyncInit(void)
{
	SDL_PropertiesID props;
	const SDL_DisplayMode *mode;
	s64 ust = 0, msc = 0, sbc = 0;
	double refresh;
	int k;

	s_syncState = -1;
	if (!g_ren.vsync || Ren_Harness_TurboTiming() || (g_ren.headless && getenv("REN_FORCE_VSYNC") == NULL) || g_window == NULL)
	{
		return;
	}
	if (getenv("REN_LOG_SYNC") != NULL)
	{
		s_syncLog = fopen(getenv("REN_LOG_SYNC"), "w");
	}
	props = SDL_GetWindowProperties(g_window);
	s_syncDisplay = SDL_GetPointerProperty(props, SDL_PROP_WINDOW_X11_DISPLAY_POINTER, NULL);
	s_syncDrawable = (unsigned long)SDL_GetNumberProperty(props, SDL_PROP_WINDOW_X11_WINDOW_NUMBER, 0);
	s_syncGet = (NativeGetSyncValuesFn)SDL_GL_GetProcAddress("glXGetSyncValuesOML");
	if (s_syncDisplay == NULL || s_syncDrawable == 0 || s_syncGet == NULL)
	{
		printf("[Renaissance] vsync: sem GLX_OML_sync_control nesta sessao; ritmo pelo relogio original\n");
		return;
	}
	if (!s_syncGet(s_syncDisplay, s_syncDrawable, &ust, &msc, &sbc) || ust <= 0 || llabs((long long)(Native_MonotonicUs() - ust)) > 2000000)
	{
		printf("[Renaissance] vsync: o monitor nao informa o vblank; ritmo pelo relogio original\n");
		return;
	}
	mode = SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(g_window));
	refresh = (mode != NULL && mode->refresh_rate > 1.0f) ? (double)mode->refresh_rate : 0.0;
	if (mode != NULL && mode->refresh_rate_denominator > 0 && mode->refresh_rate_numerator > 0)
	{
		refresh = (double)mode->refresh_rate_numerator / (double)mode->refresh_rate_denominator;
	}
	if (refresh < 1.0)
	{
		// no usable mode information: measure the refresh from the vblank counter itself
		s64 ust2 = 0, msc2 = 0;
		SDL_Delay(120);
		if (s_syncGet(s_syncDisplay, s_syncDrawable, &ust2, &msc2, &sbc) && msc2 > msc && ust2 > ust)
		{
			refresh = 1000000.0 * (double)(msc2 - msc) / (double)(ust2 - ust);
		}
	}
	k = (int)(refresh / 59.817 + 0.5);
	if (k < 1 || k > 4 || refresh / (double)k < 57.5 || refresh / (double)k > 62.5)
	{
		printf("[Renaissance] vsync: monitor a %.2f Hz nao e multiplo de 60; ritmo pelo relogio original\n", refresh);
		return;
	}
	s_syncPeriodUs = 1000000.0 / refresh;
	s_syncRefreshPerVBlank = k;
	s_syncUst0 = ust;
	s_syncMsc0 = msc;
	s_syncState = 1;
	printf("[Renaissance] vsync: quadros sincronizados com o monitor (%.3f Hz, %d atualizacao(oes) por VBlank)\n", refresh, k);
}

// Moves the freshly computed timer target onto the display's vblank grid.
internal void Native_DisplaySyncSnap(void)
{
	const u64 freq = SDL_GetPerformanceFrequency();
	s64 ust = 0, msc = 0, sbc = 0;
	s64 nowUs;
	u64 nowCounter;
	double targetUs, n, snappedUs;

	if (s_syncState == 0)
	{
		Native_DisplaySyncInit();
	}
	if (s_syncState != 1)
	{
		return;
	}
	if (!g_ren.vsync)
	{
		Native_DisplaySyncDisable("vsync = 0");
		return;
	}
	if (!s_syncGet(s_syncDisplay, s_syncDrawable, &ust, &msc, &sbc) || ust <= 0)
	{
		Native_DisplaySyncDisable("leitura do vblank falhou");
		return;
	}
	nowUs = Native_MonotonicUs();
	nowCounter = SDL_GetPerformanceCounter();
	if (nowUs - ust > 500000 || ust - nowUs > 500000)
	{
		// vblank counter stalled (window hidden / display asleep): timer step for now
		if (++s_syncFailures > 600)
		{
			Native_DisplaySyncDisable("vblank parado");
		}
		return;
	}
	s_syncFailures = 0;
	// refine the refresh period from the display's own clock
	if (msc - s_syncMsc0 > 240 && msc - s_syncMsc0 < 100000000)
	{
		const double measured = (double)(ust - s_syncUst0) / (double)(msc - s_syncMsc0);
		if (measured > s_syncPeriodUs * 0.98 && measured < s_syncPeriodUs * 1.02)
		{
			s_syncPeriodUs = measured;
		}
		if (msc - s_syncMsc0 > 36000)
		{
			s_syncUst0 = ust;
			s_syncMsc0 = msc;
		}
	}
	// timer target, in the display's clock
	targetUs = (double)nowUs + ((double)s_nextVBlankCounter - (double)nowCounter) * 1000000.0 / (double)freq;
	// nearest display vblank to (target + lead), on the grid of k refreshes
	n = floor((targetUs + s_syncLeadUs - (double)ust) / s_syncPeriodUs + 0.5);
	snappedUs = (double)ust + n * s_syncPeriodUs - s_syncLeadUs;
	if (snappedUs <= (double)nowUs)
	{
		return; // already late: let the catch-up logic deal with it
	}
	s_nextVBlankCounter = nowCounter + (u64)((snappedUs - (double)nowUs) * (double)freq / 1000000.0);
	s_vblankRemainder = 0;
}

// Called around the buffer swap: adapts the lead to the work done between the
// VBlank wait and the swap, so the swap always lands before the display vblank.
internal void Native_DisplaySyncOnSwap(void)
{
	if (s_syncState == 1 && s_syncLastVSyncReturn != 0)
	{
		const u64 freq = SDL_GetPerformanceFrequency();
		const double workUs = (double)(SDL_GetPerformanceCounter() - s_syncLastVSyncReturn) * 1000000.0 / (double)freq;
		const double maxLead = s_syncPeriodUs * 0.75;
		if (workUs < s_syncPeriodUs * 2.0)
		{
			double want = workUs * 1.35 + 2000.0;
			if (want > maxLead)
			{
				want = maxLead;
			}
			// rises at once, falls slowly
			s_syncLeadUs = (want > s_syncLeadUs) ? want : s_syncLeadUs + (want - s_syncLeadUs) * 0.01;
			if (s_syncLeadUs < 2500.0)
			{
				s_syncLeadUs = 2500.0;
			}
		}
		if (s_syncLog != NULL)
		{
			s64 ust = 0, msc = 0, sbc = 0;
			s_syncGet(s_syncDisplay, s_syncDrawable, &ust, &msc, &sbc);
			fprintf(s_syncLog, "%lld %lld %.0f %.0f %.0f\n", (long long)msc, (long long)sbc, (double)(Native_MonotonicUs() - ust), workUs, s_syncLeadUs);
		}
	}
}

// The window, the vsync option or the frame cadence changed: probe the display again.
internal void Native_DisplaySyncRestart(void)
{
	s_syncState = 0;
	s_syncLastVSyncReturn = 0;
}

int Native_DisplaySyncSwapInterval(void)
{
	return (s_syncState == 1) ? 1 : 0;
}
#else
internal void Native_DisplaySyncSnap(void) {}
internal void Native_DisplaySyncOnSwap(void) {}
int Native_DisplaySyncSwapInterval(void) { return 0; }
internal void Native_DisplaySyncRestart(void) {}
global_variable u64 s_syncLastVSyncReturn;
#endif

internal void Native_AdvanceVBlankTargetTimer(void)
{
	const u64 freq = SDL_GetPerformanceFrequency();
	// counter ticks per vblank = freq * (897619 / 53693175) sec, kept exact with a
	// running remainder. freq*897619 fits u64 for any realistic QPC frequency.
	const u64 numer = freq * NATIVE_VBLANK_GPU_CYCLES;

	s_nextVBlankCounter += numer / NATIVE_GPU_CLOCK_HZ;
	s_vblankRemainder += numer % NATIVE_GPU_CLOCK_HZ;
	if (s_vblankRemainder >= NATIVE_GPU_CLOCK_HZ)
	{
		s_nextVBlankCounter++;
		s_vblankRemainder -= NATIVE_GPU_CLOCK_HZ;
	}
}

internal void Native_AdvanceVBlankTarget(void)
{
	Native_AdvanceVBlankTargetTimer();
	Native_DisplaySyncSnap();
}

internal void Native_EnsureVBlankTarget(void)
{
	const u64 now = SDL_GetPerformanceCounter();

	if (s_nextVBlankCounter == 0)
	{
		s_nextVBlankCounter = now;
		s_vblankRemainder = 0;
		Native_AdvanceVBlankTarget();
	}
}

internal void Native_WaitUntilVBlankTarget(void)
{
	if (Ren_Harness_TurboTiming())
	{
		// NOTE(renaissance): test harness only - deterministic, unthrottled.
		return;
	}

	const u64 freq = SDL_GetPerformanceFrequency();
	const u64 spinWindow = Native_CounterFromMicroseconds(freq, NATIVE_VSYNC_SPIN_US);

	NativePerf_BeginScope(NATIVE_PERF_BUCKET_VSYNC_WAIT);
	while (1)
	{
		const u64 now = SDL_GetPerformanceCounter();

		if (now >= s_nextVBlankCounter)
		{
			NativePerf_EndScope(NATIVE_PERF_BUCKET_VSYNC_WAIT);
			return;
		}

		u64 remaining = s_nextVBlankCounter - now;
		if (remaining <= spinWindow)
		{
			// NOTE(penta3): OS sleeps can wake late. Sleep while safely far from
			// the VBlank target (high-res waitable timer), then spin only this
			// final small window so the native VBlank emitter is paced by our
			// clock, not the OS scheduler.
			while (SDL_GetPerformanceCounter() < s_nextVBlankCounter)
			{
			}

			NativePerf_EndScope(NATIVE_PERF_BUCKET_VSYNC_WAIT);
			return;
		}

		u64 sleepUs = ((remaining - spinWindow) * 1000000) / freq;
		if (sleepUs > 0)
		{
			// Cross-platform precise sleep: SDL_DelayPrecise uses the best per-OS
			// primitive (Win32 high-res waitable timer, Linux clock_nanosleep) and
			// yields the CPU instead of busy-waiting. Waking slightly late is safe:
			// the vblank schedule is absolute, so no drift accumulates and the loop
			// re-checks against the target.
			SDL_DelayPrecise(sleepUs * 1000ull);
		}
	}
}

internal void Native_EmitVBlank(void)
{
	Platform_SwapPending();
	NativeRCnt_EmitVBlank();

	if (vsync_callback != NULL)
	{
		vsync_callback();
	}

	NativeAudio_StepVBlank();
	s_nativeVBlankCount++;
}

internal int Native_CatchUpDueVBlanks(void)
{
	int emittedVBlanks = 0;

	if (Ren_Harness_TurboTiming())
	{
		return 0;
	}

	Native_EnsureVBlankTarget();

	// NOTE(aalhendi): Native host stalls can be much longer than retail frame
	// stalls, for example during window dragging or a debugger break. Replay a few
	// late VBlanks normally, but rebase pathological stalls instead of bursting
	// many callbacks into one host frame.
	{
		const u64 now = SDL_GetPerformanceCounter();

		if (now >= s_nextVBlankCounter)
		{
			const u64 freq = SDL_GetPerformanceFrequency();
			const u64 step = (freq * NATIVE_VBLANK_GPU_CYCLES) / NATIVE_GPU_CLOCK_HZ;
			const u64 dueApprox = ((now - s_nextVBlankCounter) / step) + 1;

			if (dueApprox > NATIVE_VSYNC_CATCHUP_MAX)
			{
				s_nextVBlankCounter = now;
				s_vblankRemainder = 0;
				Native_AdvanceVBlankTarget();
				return 0;
			}
		}
	}

	while (SDL_GetPerformanceCounter() >= s_nextVBlankCounter)
	{
		const u64 now = SDL_GetPerformanceCounter();

		Native_EmitVBlank();
		emittedVBlanks++;

		if (emittedVBlanks >= NATIVE_VSYNC_CATCHUP_MAX)
		{
			// NOTE(aalhendi): Keep normal late frames faithful, but rebase if the
			// due count grew past the cap while we were replaying.
			s_nextVBlankCounter = now;
			s_vblankRemainder = 0;
			Native_AdvanceVBlankTarget();
			break;
		}

		Native_AdvanceVBlankTarget();
	}

	return emittedVBlanks;
}

internal void Native_WaitAndEmitVBlank(void)
{
	Native_EnsureVBlankTarget();
	Native_WaitUntilVBlankTarget();
	Native_EmitVBlank();
	Native_AdvanceVBlankTarget();
}

int VSync(int mode)
{
	int emittedVBlanks;

	if (mode < 0)
	{
		return s_nativeVBlankCount;
	}

	int requestedVBlanks = (mode == 0) ? 1 : mode;
	emittedVBlanks = 0;

#if defined(CTR_INTERNAL)
	if (NativeReplayScheduler_ConsumeVSyncPacket(requestedVBlanks, &emittedVBlanks))
	{
		for (s32 i = 0; i < emittedVBlanks; i++)
		{
			Native_WaitAndEmitVBlank();
		}

		return s_nativeVBlankCount;
	}
#endif

	emittedVBlanks += Native_CatchUpDueVBlanks();

	for (s32 i = 0; i < requestedVBlanks; i++)
	{
		Native_WaitAndEmitVBlank();
		emittedVBlanks++;
	}

#if defined(CTR_INTERNAL)
	NativeReplayScheduler_RecordVSyncPacket(emittedVBlanks);
#endif

	s_syncLastVSyncReturn = SDL_GetPerformanceCounter();
	return s_nativeVBlankCount;
}

int Platform_GetVBlankCount(void)
{
	return s_nativeVBlankCount;
}

void Platform_WaitUntilVBlank(int targetVBlank)
{
	int emittedVBlanks = 0;
	int requestedVBlanks = targetVBlank - s_nativeVBlankCount;

	if (requestedVBlanks <= 0)
	{
		return;
	}

#if defined(CTR_INTERNAL)
	if (NativeReplayScheduler_ConsumeVSyncPacket(requestedVBlanks, &emittedVBlanks))
	{
		for (s32 i = 0; i < emittedVBlanks; i++)
		{
			Native_WaitAndEmitVBlank();
		}

		return;
	}
#endif

	emittedVBlanks += Native_CatchUpDueVBlanks();

	while (s_nativeVBlankCount < targetVBlank)
	{
		Native_WaitAndEmitVBlank();
		emittedVBlanks++;
	}

#if defined(CTR_INTERNAL)
	NativeReplayScheduler_RecordVSyncPacket(emittedVBlanks);
#endif
}

s32 NativePlatform_PathExists(const char *path)
{
#if defined(_WIN32)
	DWORD attributes;

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	attributes = GetFileAttributesA(path);
	return attributes != INVALID_FILE_ATTRIBUTES;
#else
	struct stat st;

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	return stat(path, &st) == 0;
#endif
}

s32 NativePlatform_FileExists(const char *path)
{
#if defined(_WIN32)
	DWORD attributes;

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	attributes = GetFileAttributesA(path);
	return (attributes != INVALID_FILE_ATTRIBUTES) && ((attributes & FILE_ATTRIBUTE_DIRECTORY) == 0);
#else
	struct stat st;

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	return (stat(path, &st) == 0) && S_ISREG(st.st_mode);
#endif
}

s32 NativePlatform_DirectoryExists(const char *path)
{
#if defined(_WIN32)
	DWORD attributes;

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	attributes = GetFileAttributesA(path);
	return (attributes != INVALID_FILE_ATTRIBUTES) && ((attributes & FILE_ATTRIBUTE_DIRECTORY) != 0);
#else
	struct stat st;

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	return (stat(path, &st) == 0) && S_ISDIR(st.st_mode);
#endif
}

s32 NativePlatform_MakeDir(const char *path)
{
	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

#if defined(_WIN32)
	if (CreateDirectoryA(path, NULL) != 0)
	{
		return 1;
	}

	return (GetLastError() == ERROR_ALREADY_EXISTS) || NativePlatform_PathExists(path);
#else
	if (mkdir(path, 0777) == 0)
	{
		return 1;
	}

	return (errno == EEXIST) && NativePlatform_PathExists(path);
#endif
}

s32 NativePlatform_CreateDirs(const char *path)
{
	char copy[1024];

	if ((path == NULL) || (path[0] == '\0'))
	{
		return 0;
	}

	if (!NativePath_NormalizeSlashes(copy, sizeof(copy), NativeStr8_FromCString(path)))
	{
		return 0;
	}

	char *cursor = copy;
	if (NativePath_IsSeparator((u8)cursor[0]))
	{
		cursor++;
	}
#if defined(_WIN32)
	if ((cursor[0] != '\0') && (cursor[1] == ':') && NativePath_IsSeparator((u8)cursor[2]))
	{
		cursor += 3;
	}
#endif

	while (*cursor != '\0')
	{
		if (NativePath_IsSeparator((u8)*cursor))
		{
			char saved = *cursor;

			*cursor = '\0';
			if ((copy[0] != '\0') && !NativePlatform_MakeDir(copy))
			{
				return 0;
			}
			*cursor = saved;
		}
		cursor++;
	}

	return (copy[0] == '\0') || NativePlatform_MakeDir(copy);
}
