// nui_bot: drives the example window "nuiex" with requested input and checks the effects.
// Run as the client-enter bot; ship nui_ev.nss and nui_win.nss as further --bot files.
// Every step is a request (a click frame in dry and sdl mode); with -Clicks sdl the runner clicks and
// types, in dry mode (or without -Clicks) the bot also makes the same change by script. Every check reads the effect
// (module int, bind value), never the request. Timeline: >= 3 s between a request and its check.
#include "lib_selftest"
#include "nui_win"

int Tok() { return NuiFindWindow(GetFirstPC(), NUIEX_WIN); }

string BindText(string sBind) { return JsonGetString(NuiGetBind(GetFirstPC(), Tok(), sBind)); }

void Open()
{
    NuiExOpen(GetFirstPC());
}

void PressButton()
{
    if(StClickDry()) NuiExPress(GetFirstPC(), Tok());
    StClick(NUIEX_BTN_X, NUIEX_BTN_Y, "button");
}

void CheckButton()
{
    int n = GetLocalInt(GetModule(), "NUIEX_CLICKS");
    string s = BindText("lbl");
    StCheck("button_effect", n == 1 && s == "Clicked 1", "presses " + IntToString(n) + ", label '" + s + "'");
    StShot("after_button", NUIEX_WIN);
}

void ToggleCheck()
{
    if(StClickDry()) NuiSetBind(GetFirstPC(), Tok(), "chk", JsonBool(TRUE));
    StClick(NUIEX_CHK_X, NUIEX_CHK_Y, "checkbox");
}

void CheckCheck()
{
    int b = JsonGetInt(NuiGetBind(GetFirstPC(), Tok(), "chk"));
    StCheck("checkbox_flipped", b, "bind " + IntToString(b) + ", watch events "
            + IntToString(GetLocalInt(GetModule(), "NUIEX_WATCH_chk")));
}

void TypeText()
{
    if(StClickDry()) NuiSetBind(GetFirstPC(), Tok(), "txt", JsonString(NUIEX_TEXT));
    StClick(NUIEX_TXT_X, NUIEX_TXT_Y, "text", NUIEX_TEXT);
}

void CheckText(string sName, string sWant)
{
    string s = BindText("txt");
    StCheck(sName, s == sWant, "bind '" + s + "', want '" + sWant + "', watch events "
            + IntToString(GetLocalInt(GetModule(), "NUIEX_WATCH_txt")));
}

// one Backspace into the focused text edit: the text loses its last character
void PressBackspace()
{
    string sCut = GetStringLeft(NUIEX_TEXT, GetStringLength(NUIEX_TEXT) - 1);
    if(StClickDry()) NuiSetBind(GetFirstPC(), Tok(), "txt", JsonString(sCut));
    StClick(NUIEX_TXT_X, NUIEX_TXT_Y, "backspace", "#key:Backspace");
}

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "NUIEX");
    // replaces the module's own NUI handler for this session of the test copy
    SetEventScript(GetModule(), EVENT_SCRIPT_MODULE_ON_NUI_EVENT, "nui_ev");
    StLog("mode " + (StClickDry() ? "dry" : "input"));
    DelayCommand(2.0, Open());
    DelayCommand(3.5, StShot("window_open", NUIEX_WIN));
    DelayCommand(5.0, PressButton());
    DelayCommand(8.0, CheckButton());
    DelayCommand(10.0, ToggleCheck());
    DelayCommand(13.0, CheckCheck());
    DelayCommand(15.0, TypeText());
    // the runner sends a typing request as ~15 event batches (click, End, 12 x Backspace, text); measured
    // 8.4-8.7 s on a real PC, so wait 20 s before checking
    DelayCommand(35.0, CheckText("text_typed", NUIEX_TEXT));
    DelayCommand(37.0, PressBackspace());
    DelayCommand(41.0, CheckText("key_backspace", GetStringLeft(NUIEX_TEXT, GetStringLength(NUIEX_TEXT) - 1)));
    DelayCommand(43.0, StDone());
}
