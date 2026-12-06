// nui_win: the example window "nuiex" and its effect, shared by nui_bot and nui_ev (include only).
// Fixed geometry: window at 100,100, size 400x300. At UI scale 1.0 client pixels = NUI pixels, so the
// click points below are client pixels, measured on a shot: widgets without a width are 150 px wide.
// After a layout change run with -Clicks dry and check the points with tools/click_marks.py.
#include "nw_inc_nui"

const string NUIEX_WIN = "nuiex";
const string NUIEX_TEXT = "hello nwn";

const int NUIEX_BTN_X = 185;   // button: x 112..259, y 181..238
const int NUIEX_BTN_Y = 209;
const int NUIEX_CHK_X = 119;   // the box of the checkbox
const int NUIEX_CHK_Y = 262;
const int NUIEX_TXT_X = 185;   // text edit: x 112..259, y 289..326
const int NUIEX_TXT_Y = 307;

// Opens the window for oPC (closes an older copy first) and returns its token.
int NuiExOpen(object oPC)
{
    int nOld = NuiFindWindow(oPC, NUIEX_WIN);
    if(nOld) NuiDestroy(oPC, nOld);
    json jRows = JsonArray();
    jRows = JsonArrayInsert(jRows, NuiHeight(NuiLabel(NuiBind("lbl"), JsonInt(NUI_HALIGN_LEFT), JsonInt(NUI_VALIGN_MIDDLE)), 32.0));
    jRows = JsonArrayInsert(jRows, NuiHeight(NuiId(NuiButton(JsonString("Press")), "btn"), 60.0));
    jRows = JsonArrayInsert(jRows, NuiHeight(NuiCheck(JsonString("Option"), NuiBind("chk")), 40.0));
    jRows = JsonArrayInsert(jRows, NuiHeight(NuiTextEdit(JsonString("type here"), NuiBind("txt"), 64, FALSE), 40.0));
    jRows = JsonArrayInsert(jRows, NuiSpacer());
    json jWin = NuiWindow(NuiCol(jRows), JsonString("NUI example"), NuiBind("geometry"), JsonBool(FALSE),
                          JsonBool(FALSE), JsonBool(FALSE), JsonBool(FALSE), JsonBool(TRUE));
    int nTok = NuiCreate(oPC, jWin, NUIEX_WIN);
    NuiSetBind(oPC, nTok, "geometry", NuiRect(100.0, 100.0, 400.0, 300.0));
    NuiSetBind(oPC, nTok, "lbl", JsonString("Not clicked"));
    NuiSetBind(oPC, nTok, "chk", JsonBool(FALSE));
    NuiSetBind(oPC, nTok, "txt", JsonString(""));
    NuiSetBindWatch(oPC, nTok, "chk", TRUE);
    NuiSetBindWatch(oPC, nTok, "txt", TRUE);
    return nTok;
}

// The effect of the button: counts presses in module int NUIEX_CLICKS and shows the count in the label.
void NuiExPress(object oPC, int nTok)
{
    int n = GetLocalInt(GetModule(), "NUIEX_CLICKS") + 1;
    SetLocalInt(GetModule(), "NUIEX_CLICKS", n);
    NuiSetBind(oPC, nTok, "lbl", JsonString("Clicked " + IntToString(n)));
}
