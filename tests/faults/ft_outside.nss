// ft_outside: fault case click_outside. A request outside the client area must be refused by the injector (journal
// state "failed", nothing held), and the next request of the same run must still reach the window: FAIL input_refused
// for the first, PASS button_effect for the second. Needs -Clicks sdl.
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
    DelayCommand(4.0, StClick(5000, 5000, "outside"));
    DelayCommand(12.0, StClick(NUIEX_BTN_X, NUIEX_BTN_Y, "button"));
    DelayCommand(18.0, CheckButton());
    DelayCommand(20.0, StDone());
}
