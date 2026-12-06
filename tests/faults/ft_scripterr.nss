// ft_scripterr: fault case script_error. A division by zero at run time; tools/log_errors.py must FAIL.
#include "lib_selftest"

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    StCheck("before_error", TRUE);
    DelayCommand(2.0, StDone());   // queued before the error, so the run still ends
    int nZero = GetLocalInt(GetModule(), "FAULT_ZERO");   // 0 at run time, unknown to the compiler
    StLog("never logged " + IntToString(1 / nZero));
}
