// cap_main: entry of the capability suite (client-enter bot, prefix CAP).
// Order: cap_nui (about 115 s), cap_world (about 40 s), cap_panels (about 42 s), then StDone (about 200 s in all).
// Panels run last: a panel that stays open must not block the other groups.
// make_test_mod hooks only client-enter, so the module events the checks read are set here
// for the session of the test copy (the module's own handlers for them are replaced, nothing restored).
#include "cap_inc"

void main()
{
    object oMod = GetModule();
    SetLocalString(oMod, "ST_PREFIX", "CAP");
    SetLocalInt(oMod, "CAP_DRY", StClickDry());
    StLog("mode " + (CapDry() ? "dry" : "input"));
    SetEventScript(oMod, EVENT_SCRIPT_MODULE_ON_NUI_EVENT, "cap_ev");
    SetEventScript(oMod, EVENT_SCRIPT_MODULE_ON_PLAYER_GUIEVENT, "cap_ev");
    SetEventScript(oMod, EVENT_SCRIPT_MODULE_ON_PLAYER_CHAT, "cap_ev");
    SetLocalString(oMod, "CAP_ORDER", "cap_nui cap_world cap_panels");
    DelayCommand(2.0, CapNext());
}
