// ft_pass: a bot that passes (one true check, done). Used by the cases whose fault is outside the bot: a stale
// module identity, an old run folder, a HAK the run did not give.
#include "lib_selftest"

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "FAULT");
    StCheck("planted_pass", TRUE);
    DelayCommand(1.0, StDone());
}
