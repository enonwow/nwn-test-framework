// smoke_bot: the smallest complete bot. Set it as the module's OnClientEnter script.
// Three checks on engine facts, then the SUMMARY line and the done code 24.
#include "lib_selftest"

void main()
{
    object oPC = GetEnteringObject();
    SetLocalString(GetModule(), "ST_PREFIX", "SMOKE");
    StCheck("entering_is_pc", GetIsPC(oPC));
    StCheck("module_name_set", GetModuleName() != "", GetModuleName());
    StCheck("area_exists", GetIsObjectValid(GetFirstArea()));
    StDone();
}
