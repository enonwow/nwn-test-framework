// ft_clickmiss: fault case click_miss. The example window opens, the click goes far from its button
// (outside the window), so the effect check must FAIL. Needs -Clicks sdl: in dry mode nothing clicks.
#include "lib_selftest"
#include "nui_win"

void Open() { NuiExOpen(GetFirstPC()); }

void CheckButton()
{
    int n = GetLocalInt(GetModule(), "NUIEX_CLICKS");
    StCheck("button_effect", n == 1, "presses " + IntToString(n));
}

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    SetEventScript(GetModule(), EVENT_SCRIPT_MODULE_ON_NUI_EVENT, "nui_ev");
    DelayCommand(2.0, Open());
    DelayCommand(4.0, StClick(NUIEX_BTN_X + 500, NUIEX_BTN_Y + 300, "far_from_button"));
    DelayCommand(8.0, CheckButton());
    DelayCommand(10.0, StDone());
}
