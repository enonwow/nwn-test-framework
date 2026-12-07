// st_shot: pixel-code signalling to the runner (test modules only).
// Protocol: a 50x50 NUI window "st_sig" at GUI (0,0) filled with one colour. The runner reads the
// client pixel (25,25) and acts on the code:
//   code 1..21    colour (255, code*10, 255)          shot sig_<code>.png
//   code 101..121 colour (255, (code-100)*10, 128)    shot sig_<code>.png (page 2, shots 22..42)
//   code 22 film, 23 burst of frames, 24 done (the runner closes the client).
// Keep >= 1 s between two codes: the runner polls at about 25 Hz and a busy client can take
// 100+ ms to capture.
#include "nw_inc_nui"
#include "st_core"

const int ST_CODE_FILM  = 22;
const int ST_CODE_BURST = 23;
const int ST_CODE_DONE  = 24;

// Sends the corner geometry as a value that differs from the previous one (height 50 / 51):
// the same rect again does not reach the client, and a window it had centred would stay centred.
// The code pixel (25,25) is inside the square at UI scale 1.0 (50 px) and 1.3 (65 px).
void StSigGeom(object oPC, int nTok)
{
    int h = GetLocalInt(GetModule(), "ST_SIG_H") == 50 ? 51 : 50;
    SetLocalInt(GetModule(), "ST_SIG_H", h);
    NuiSetBind(oPC, nTok, "g", NuiRect(0.0, 0.0, 50.0, IntToFloat(h)));
}

// 0.5 s after a signal: if the window is off the corner, log it and send the geometry again
// (at most nLeft tries, 0.5 s apart).
void StSigPlace(object oPC, string sId, int nLeft)
{
    int nTok = NuiFindWindow(oPC, sId);
    if(!nTok) return;
    json jG = NuiGetBind(oPC, nTok, "g");
    int bOff = JsonGetFloat(JsonObjectGet(jG, "x")) != 0.0 || JsonGetFloat(JsonObjectGet(jG, "y")) != 0.0;
    if(bOff) StLog("STSIG " + sId + " off corner " + JsonDump(jG) + ", geometry sent again");
    StSigGeom(oPC, nTok);
    if(bOff && nLeft > 1) DelayCommand(0.5, StSigPlace(oPC, sId, nLeft - 1));
}

// Returns the token of the signal window sId, creating it when missing. bTop: re-create it when a
// window opened after it (a newer token is drawn above it and a translucent one tints the code).
// The module int ST_SIG_TOP turns bTop on for StSig; StDone always uses it.
int StSigWindow(object oPC, string sId = "st_sig", int bTop = FALSE)
{
    int nTok = NuiFindWindow(oPC, sId), i = 0, n = bTop ? NuiGetNthWindow(oPC, 0) : 0;
    while(nTok && n)
    {
        if(n > nTok) { NuiDestroy(oPC, nTok); nTok = 0; }
        else { i++; n = NuiGetNthWindow(oPC, i); }
    }
    if(!nTok)
    {
        // scissor FALSE: TRUE on the last draw layer blanks the window
        json jDraw = JsonArrayInsert(JsonArray(), NuiDrawListRect(JsonBool(TRUE), NuiBind("c"), JsonBool(TRUE),
                                     JsonFloat(0.0), NuiRect(-20.0, -20.0, 80.0, 80.0)));
        // geometry from the bind "g": a rect written into NuiWindow did not stay in the corner at UI 1.3
        json jWin = NuiWindow(NuiDrawList(NuiSpacer(), JsonBool(FALSE), jDraw), JsonBool(FALSE), NuiBind("g"),
                              JsonBool(FALSE), JsonBool(FALSE), JsonBool(FALSE), JsonBool(FALSE), JsonBool(FALSE));
        nTok = NuiCreate(oPC, jWin, sId);
        // a scripted event raised from this window may read its "geometry" bind
        NuiSetBind(oPC, nTok, "geometry", NuiRect(0.0, 0.0, 50.0, 50.0));
    }
    StSigGeom(oPC, nTok);
    DelayCommand(0.5, StSigPlace(oPC, sId, 4));
    return nTok;
}

// The colour of a pixel code: page 1 (codes < 100) or page 2 (codes > 100).
json StSigColor(int nCode)
{
    return nCode > 100 ? NuiColor(255, (nCode - 100) * 10, 128) : NuiColor(255, nCode * 10, 255);
}

void StSig(int nCode);
// 0.5 s after a signal: set the colour again; a missing window is re-created (at most 3 times).
void StSigAgain(object oPC, int nCode)
{
    int nTok = NuiFindWindow(oPC, "st_sig");
    if(!nTok)
    {
        int nTry = GetLocalInt(GetModule(), "ST_SIG_TRY") + 1;
        SetLocalInt(GetModule(), "ST_SIG_TRY", nTry);
        if(nTry <= 3) StSig(nCode);
        return;
    }
    NuiSetBind(oPC, nTok, "c", JsonNull());
    NuiSetBind(oPC, nTok, "c", StSigColor(nCode));
}

// Shows pixel code nCode in the signal window of the first PC.
void StSig(int nCode)
{
    object oPC = GetFirstPC();
    int nTok = StSigWindow(oPC, "st_sig", GetLocalInt(GetModule(), "ST_SIG_TOP"));
    NuiSetBind(oPC, nTok, "c", StSigColor(nCode));
    DelayCommand(0.5, StSigAgain(oPC, nCode));
}

// Checks that window sWin exists and its geometry bind sGeom has a non-zero size, and that the same
// window (same token) kept the size it had at the previous check. Call >= 0.5 s after opening.
// A window that sets its own geometry bind passes even when the engine did not build it.
int StWindowOk(string sWin, string sGeom = "geometry")
{
    object oPC = GetFirstPC();
    int nTok = NuiFindWindow(oPC, sWin);
    json jG = nTok ? NuiGetBind(oPC, nTok, sGeom) : JsonNull();
    float w = JsonGetFloat(JsonObjectGet(jG, "w")), h = JsonGetFloat(JsonObjectGet(jG, "h"));
    int bOk = nTok > 0 && w > 0.0 && h > 0.0;
    StCheck("window_built " + sWin, bOk, bOk ? "" : "window not built (token " + IntToString(nTok)
            + ", geometry " + FloatToString(w, 0, 0) + "x" + FloatToString(h, 0, 0) + ")");
    if(bOk)
    {
        object m = GetModule();
        string sK = "ST_GEOM_" + sWin;
        if(GetLocalInt(m, sK + "_T") == nTok && (FloatToInt(w + 0.5) != GetLocalInt(m, sK + "_W") || FloatToInt(h + 0.5) != GetLocalInt(m, sK + "_H")))
            StCheck("window_fixed_size " + sWin, FALSE, IntToString(GetLocalInt(m, sK + "_W")) + "x" + IntToString(GetLocalInt(m, sK + "_H"))
                    + " -> " + FloatToString(w, 0, 0) + "x" + FloatToString(h, 0, 0));
        SetLocalInt(m, sK + "_T", nTok); SetLocalInt(m, sK + "_W", FloatToInt(w + 0.5)); SetLocalInt(m, sK + "_H", FloatToInt(h + 0.5));
    }
    return bOk;
}

// Runs StWindowOk (for use in DelayCommand, which needs a void call).
void StWindowCheck(string sWin, string sGeom = "geometry") { StWindowOk(sWin, sGeom); }

// Runs StWindowOk fDelay seconds from now (at least 0.5 s, so the geometry bind is filled).
void StWindowOkAfter(string sWin, float fDelay = 0.6, string sGeom = "geometry")
{
    DelayCommand(fDelay < 0.5 ? 0.5 : fDelay, StWindowCheck(sWin, sGeom));
}

// Shot number n (1..42) named sName (1..40 characters A-Z a-z 0-9 _ . -): logs "shot <name> code <code>" and sends the code
// (n for 1..21, 100 + n - 21 for 22..42). sWin: when given, StWindowOk runs first.
// The first shot also logs "STSCALE <gui scale> <width>x<height>" of the client.
void StShot(string sName, string sWin = "")
{
    if(sWin != "") StWindowOk(sWin);
    int n = GetLocalInt(GetModule(), "ST_SHOT") + 1;
    if(n > 42 || !StNameOk(sName)) { StCheck("shot_valid " + sName, FALSE, "at most 42 shots; name: 1..40 characters A-Z a-z 0-9 _ . -"); return; }
    SetLocalInt(GetModule(), "ST_SHOT", n);
    int nCode = n > 21 ? 100 + n - 21 : n;
    object oPC = GetFirstPC();
    if(!GetLocalInt(GetModule(), "ST_SCALE_LOG"))
    {
        SetLocalInt(GetModule(), "ST_SCALE_LOG", TRUE);
        StLog("STSCALE " + IntToString(GetPlayerDeviceProperty(oPC, PLAYER_DEVICE_PROPERTY_GUI_SCALE)) + " "
              + IntToString(GetPlayerDeviceProperty(oPC, PLAYER_DEVICE_PROPERTY_GUI_WIDTH)) + "x"
              + IntToString(GetPlayerDeviceProperty(oPC, PLAYER_DEVICE_PROPERTY_GUI_HEIGHT)));
    }
    StLog("shot " + sName + " code " + IntToString(nCode));
    StSig(nCode);
}

// Logs the SUMMARY line and sends the done code 24 above every other window.
void StDone()
{
    StSummary();
    SetLocalInt(GetModule(), "ST_SIG_TOP", TRUE);
    StSig(ST_CODE_DONE);
}
