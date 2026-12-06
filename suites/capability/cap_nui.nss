// cap_nui: NUI group of the capability suite. One window "capwin" per step, rebuilt with one control,
// always at the same geometry; the effect is a NUI event (cap_ev -> CAP_EV) or a bind value.
// Timeline per step: open at t, input at t+1, check at t+1+Wait(i), next step 1 s later.
// Steps 0-3 5.5 s each, combo 7, slider 6.5, text 13, multiline 15, list 10, tabs 5.5, colour 5.5,
// tooltip 5, drag 6.5, resize 6.5, collapse 5.5, close 5.5: about 114 s for the group (+1 s start).
#include "cap_inc"

// ---- coordinates: measured at 1280x960, UI scale 1.0 (first guesses, verify on click frames) ----
// Window capwin at 400,200 size 420x320; content assumed at x 412 (pad 12), y 241 (title 33 + pad 8);
// every control is 300 px wide, so its centre x is 562.
const float CAP_WX = 400.0;
const float CAP_WY = 200.0;
const float CAP_WW = 420.0;
const float CAP_WH = 320.0;
const int CAP_MID_X = 562;      // centre x of every control
const int CAP_Y60 = 271;        // centre y of a 60 px control (button, image button, tooltip button)
const int CAP_Y40 = 261;        // centre y of a 40 px control (checkbox, options, combo, slider, text, tabs)
const int CAP_CHK_X = 422;      // the box of the checkbox
const int CAP_OPT3_X = 627;     // third of three radio options / tabs (300 px split in three)
const int CAP_COMBO_PICK_X = 440;   // third entry of the opened combo list (entries 23 px apart)
const int CAP_COMBO_PICK_Y = 342;
const int CAP_SLIDE_X0 = 420;   // slider drag start (left end) ...
const int CAP_SLIDE_X1 = 704;   // ... and end (right end)
const int CAP_MULTI_Y = 301;    // inside the 120 px multiline field
const int CAP_ROW0_Y = 260;     // first visible row of the list (rows 30 px, border 4)
const int CAP_LIST_Y = 341;     // middle of the 200 px list (wheel point)
const int CAP_COLOR_X = 472;    // inside the saturation/value square of the colour picker
const int CAP_COLOR_Y = 301;
const int CAP_TITLE_X = 610;    // title bar, drag start; dragged by +100,+80
const int CAP_TITLE_Y = 215;
const int CAP_GRIP_X = 817;     // bottom-right resize grip; dragged by +80,+60
const int CAP_GRIP_Y = 517;
const int CAP_COLLAPSE_X = 777; // collapse arrow, left of the close X
const int CAP_CLOSE_X = 802;    // close X, right end of the title bar
const int CAP_BAR_Y = 216;
// ---- end of coordinates ----

const int CAP_NUI_STEPS = 16;

int Tok() { return NuiFindWindow(CapPC(), CAP_WIN); }
json Val() { return NuiGetBind(CapPC(), Tok(), "val"); }
float Geo(string sKey) { return JsonGetFloat(JsonObjectGet(NuiGetBind(CapPC(), Tok(), "geometry"), sKey)); }
json Sz(json j, float w, float h) { return NuiHeight(NuiWidth(j, w), h); }
json Strs(string a, string b, string c)
{
    return JsonArrayInsert(JsonArrayInsert(JsonArrayInsert(JsonArray(), JsonString(a)), JsonString(b)), JsonString(c));
}

string StepName(int i)
{
    switch(i)
    {
        case 0: return "nui_button";      case 1: return "nui_image_button"; case 2: return "nui_checkbox";
        case 3: return "nui_radio";       case 4: return "nui_combo";        case 5: return "nui_slider";
        case 6: return "nui_text";        case 7: return "nui_multiline";    case 8: return "nui_list";
        case 9: return "nui_tabs";        case 10: return "nui_color";       case 11: return "nui_tooltip";
        case 12: return "nui_drag_window"; case 13: return "nui_resize";     case 14: return "nui_collapse";
    }
    return "nui_close";
}

json Control(int i)
{
    json jBtn = Sz(NuiId(NuiButton(JsonString("Press")), "ctl"), 300.0, 60.0);
    switch(i)
    {
        case 0: return jBtn;
        case 1: return Sz(NuiId(NuiButtonImage(JsonString("is_bless")), "ctl"), 300.0, 60.0);
        case 2: return Sz(NuiCheck(JsonString("Option"), NuiBind("val")), 300.0, 40.0);
        case 3: return Sz(NuiOptions(NUI_DIRECTION_HORIZONTAL, Strs("A", "B", "C"), NuiBind("val")), 300.0, 40.0);
        case 4:
        {
            json jE = JsonArrayInsert(JsonArray(), NuiComboEntry("Alpha", 0));
            jE = JsonArrayInsert(JsonArrayInsert(jE, NuiComboEntry("Beta", 1)), NuiComboEntry("Gamma", 2));
            return Sz(NuiCombo(jE, NuiBind("val")), 300.0, 40.0);
        }
        case 5: return Sz(NuiSlider(NuiBind("val"), JsonInt(0), JsonInt(10), JsonInt(1)), 300.0, 40.0);
        case 6: return Sz(NuiTextEdit(JsonString("type"), NuiBind("val"), 64, FALSE), 300.0, 40.0);
        case 7: return Sz(NuiTextEdit(JsonString("type"), NuiBind("val"), 256, TRUE), 300.0, 120.0);
        case 8:
        {
            json jCell = NuiListTemplateCell(NuiId(NuiButton(NuiBind("rows")), "row"), 0.0, TRUE);
            return Sz(NuiList(JsonArrayInsert(JsonArray(), jCell), JsonInt(30), 30.0), 300.0, 200.0);
        }
        case 9: return Sz(NuiToggles(NUI_DIRECTION_HORIZONTAL, Strs("Tab 1", "Tab 2", "Tab 3"), NuiBind("val")), 300.0, 40.0);
        case 10: return Sz(NuiColorPicker(NuiBind("val")), 300.0, 220.0);
        case 11: return NuiTooltip(jBtn, JsonString("CAP tooltip"));
    }
    return Sz(NuiLabel(JsonString("Window"), JsonInt(NUI_HALIGN_LEFT), JsonInt(NUI_VALIGN_MIDDLE)), 300.0, 40.0);
}

json StartVal(int i)
{
    if(i == 2) return JsonBool(FALSE);
    if(i == 6 || i == 7) return JsonString("");
    if(i == 10) return NuiColor(255, 0, 0);
    return JsonInt(0);
}

void Open(int i)
{
    int nOld = Tok();
    if(nOld) NuiDestroy(CapPC(), nOld);
    json jRoot = NuiCol(JsonArrayInsert(JsonArrayInsert(JsonArray(), Control(i)), NuiSpacer()));
    json jWin = NuiWindow(jRoot, JsonString("CAP"), NuiBind("geometry"), JsonBool(TRUE), NuiBind("collapsed"),
                          JsonBool(TRUE), JsonBool(FALSE), JsonBool(TRUE));
    int t = NuiCreate(CapPC(), jWin, CAP_WIN);
    SetLocalInt(GetModule(), "CAP_TOK", t);
    SetLocalString(GetModule(), "CAP_EV", "");
    SetLocalInt(GetModule(), "CAP_EV_IDX", -1);
    NuiSetBind(CapPC(), t, "geometry", NuiRect(CAP_WX, CAP_WY, CAP_WW, CAP_WH));
    NuiSetBind(CapPC(), t, "collapsed", JsonBool(FALSE));
    NuiSetBind(CapPC(), t, "val", StartVal(i));
    if(i != 8) return;
    json jRows = JsonArray();
    int n;
    for(n = 0; n < 30; n++) jRows = JsonArrayInsert(jRows, JsonString("Row " + IntToString(n)));
    NuiSetBind(CapPC(), t, "rows", jRows);
}

// seconds between the input and the check
float Wait(int i)
{
    switch(i)
    {
        case 4: return 5.0;  case 5: return 4.5;  case 6: return 11.0;  case 7: return 13.0;  case 8: return 8.0;
        case 11: return 3.0; case 12: return 4.5; case 13: return 4.5;
    }
    return 3.5;
}

// list: after the first row click, record its index, then wheel down and click the same point again
void ListWheel()
{
    int nIdx = GetLocalInt(GetModule(), "CAP_EV_IDX");
    SetLocalInt(GetModule(), "CAP_IDX1", nIdx);
    string sEv = GetLocalString(GetModule(), "CAP_EV");
    CapResult("nui_list", Tok() != 0, sEv == "click:row", "click on the first row", "event '" + sEv + "' row " + IntToString(nIdx));
    StClick(CAP_MID_X, CAP_LIST_Y, "nui_list_wheel", "#wheel", -5);
    StClick(CAP_MID_X, CAP_ROW0_Y, "nui_list_row2");
}

void Input(int i)
{
    string s = StepName(i);
    switch(i)
    {
        case 2: StClick(CAP_CHK_X, CAP_Y40, s); return;
        case 3: case 9: StClick(CAP_OPT3_X, CAP_Y40, s); return;
        case 4: StClick(CAP_MID_X, CAP_Y40, "nui_combo_open"); StClick(CAP_COMBO_PICK_X, CAP_COMBO_PICK_Y, "nui_combo_pick"); return;
        case 5: StClick(CAP_SLIDE_X0, CAP_Y40, s, "#drag", 300, CAP_SLIDE_X1, CAP_Y40); return;
        case 6: StClick(CAP_MID_X, CAP_Y40, s, "cap text"); return;
        case 7: StClick(CAP_MID_X, CAP_MULTI_Y, s, "abc"); StClick(CAP_MID_X, CAP_MULTI_Y, "nui_multi_enter", "#key:Enter"); return;
        case 8: StClick(CAP_MID_X, CAP_ROW0_Y, "nui_list_row"); DelayCommand(3.0, ListWheel()); return;
        case 10: StClick(CAP_COLOR_X, CAP_COLOR_Y, s); return;
        case 11: StClick(CAP_MID_X, CAP_Y60, s, "#hover", 1200); return;
        case 12: StClick(CAP_TITLE_X, CAP_TITLE_Y, s, "#drag", 300, CAP_TITLE_X + 100, CAP_TITLE_Y + 80); return;
        case 13: StClick(CAP_GRIP_X, CAP_GRIP_Y, s, "#drag", 300, CAP_GRIP_X + 80, CAP_GRIP_Y + 60); return;
        case 14: StClick(CAP_COLLAPSE_X, CAP_BAR_Y, s); return;
        case 15: StClick(CAP_CLOSE_X, CAP_BAR_Y, s); return;
    }
    StClick(CAP_MID_X, CAP_Y60, s);   // 0 button, 1 image button
}

void Check(int i)
{
    string s = StepName(i), sEv = GetLocalString(GetModule(), "CAP_EV");
    int bWin = Tok() != 0;
    int nVal = JsonGetInt(Val());
    string sV = "bind " + JsonDump(Val());
    switch(i)
    {
        case 0: case 1: CapResult(s, bWin, sEv == "click:ctl", "left click", "event '" + sEv + "'"); return;
        case 2: CapResult(s, bWin, nVal == 1 || sV == "bind true", "left click on the box", sV); return;
        case 3: case 9: CapResult(s, bWin, nVal > 0, "left click on the third option", sV); return;
        case 4: CapResult(s, bWin, nVal > 0, "click to open, click on the third entry", sV); return;
        case 5: CapResult(s, bWin, nVal >= 5, "drag left to right end", sV); return;
        case 6: CapResult(s, bWin, JsonGetString(Val()) == "cap text", "text 'cap text'", sV); return;
        case 7: CapResult(s, bWin, FindSubString(JsonGetString(Val()), "\n") >= 0, "text 'abc' + key Enter", sV); return;
        case 8:
        {
            int n1 = GetLocalInt(GetModule(), "CAP_IDX1"), n2 = GetLocalInt(GetModule(), "CAP_EV_IDX");
            CapResult("nui_list_wheel", bWin, n2 > n1, "wheel -5 on the list, click on the first visible row",
                      "row " + IntToString(n1) + " before, " + IntToString(n2) + " after");
            return;
        }
        case 10: CapResult(s, bWin, JsonDump(Val()) != JsonDump(StartVal(10)), "left click in the colour square", sV); return;
        case 11: if(bWin) CapShotOnly(s, "hover 1200 ms on the button"); else CapResult(s, FALSE, FALSE, "", "window not built"); return;
        case 12: CapResult(s, bWin, fabs(Geo("x") - CAP_WX) > 20.0, "drag on the title bar by +100,+80", "x " + FloatToString(Geo("x"), 0, 0)); return;
        case 13: CapResult(s, bWin, fabs(Geo("w") - CAP_WW) > 20.0, "drag on the corner by +80,+60", "w " + FloatToString(Geo("w"), 0, 0)); return;
        case 14: CapResult(s, bWin, JsonDump(NuiGetBind(CapPC(), Tok(), "collapsed")) == "true", "click on the collapse arrow",
                           "collapsed " + JsonDump(NuiGetBind(CapPC(), Tok(), "collapsed"))); return;
    }
    // close: the window was built (token at open) and is gone or sent a close event
    int bPre = GetLocalInt(GetModule(), "CAP_TOK") != 0;
    CapResult(s, bPre, !bWin || GetStringLeft(sEv, 5) == "close", "click on the close X", "event '" + sEv + "', open " + IntToString(bWin));
}

void Step(int i)
{
    if(i >= CAP_NUI_STEPS)
    {
        if(Tok()) NuiDestroy(CapPC(), Tok());
        CapNext();
        return;
    }
    Open(i);
    if(i == 0) DelayCommand(0.5, StShot("shot_nui_window", CAP_WIN));
    DelayCommand(1.0, Input(i));
    DelayCommand(1.0 + Wait(i), Check(i));
    DelayCommand(2.0 + Wait(i), Step(i + 1));
}

void main()
{
    Step(0);
}
