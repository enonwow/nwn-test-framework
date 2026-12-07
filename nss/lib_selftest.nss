// lib_selftest: the whole bot library in one include (test modules only, never shipped).
// Public functions:
//   st_core
//     StPrefix()                       log prefix of the run (module string ST_PREFIX, default STLOG)
//     StLog(s)                         writes "<prefix> <s>" to the client log
//     StNote(s)                        same as StLog
//     StCheck(name, ok, info)          logs "<prefix> PASS|FAIL <name> | <info>" and counts it
//     StSummary()                      logs "<prefix> SUMMARY <n> checks, <f> FAIL"
//     StNameOk(s)                      TRUE for 1..40 characters A-Z a-z 0-9 _ . - (shot and request names)
//   st_shot
//     StSig(code)                      shows a pixel code in the signal window at GUI (0,0)
//     StShot(name, win)                next shot: logs "shot <name> code <N>" and signals N
//     StWindowOk(win, geom)            PASS when window win is built and kept its size
//     StWindowOkAfter(win, delay)      StWindowOk after a delay (>= 0.5 s)
//     StDone()                         StSummary, then done code 24 above every window
//   st_click
//     StClick(x, y, name, txt, ...)    asks the runner for a real click, hover, drag or typing
//     StClickDry()                     TRUE when the runner does not click
//   st_text
//     StTlk(row)                       text of a row of the module's custom TLK
//     StCheckText(name, got, want, s)  checks a text against a StrRef or a literal
//     StCheckTlk(name, got, row)       checks a text against a custom TLK row
#include "st_core"
#include "st_shot"
#include "st_click"
#include "st_text"
