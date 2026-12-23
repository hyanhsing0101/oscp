#include "copyright.h"
#include "system.h"
#include "synch.h"
#include "threadsbar.h"

enum BarrierMode { BarrierTextbook, BarrierFixed };
enum DelayMode { DelayNone, DelayBusy, DelaySleep, DelayTicks };

static const int MaxThreads = 64;
static int nThreads = 10;
static int nTicks = 1000;
static BarrierMode barrierMode = BarrierFixed;
static DelayMode delayMode = DelayTicks;
static bool traceTicks = FALSE;
static bool randomTimer = FALSE;
static const char *delayNames[] = { "none", "busy", "sleep", "ticks" };
static char threadNames[MaxThreads][24];
static Semaphore *mutex;
static Semaphore *barrier;
static int count = 0;
static int lastCount = 0;
static int passed = 0;

static void
BadOption(const char *message)
{
    fprintf(stderr, "%s; use -help-lab3\n", message);
    Exit(2);
}

static int
Number(const char *text, int minimum, int maximum)
{
    int value = 0;
    if (*text == '\0') BadOption("Empty number");
    for (const char *p = text; *p; p++) {
        if (*p < '0' || *p > '9' || value > (maximum - (*p - '0')) / 10)
            BadOption("Invalid number or out of range");
        value = value * 10 + (*p - '0');
    }
    if (value < minimum || value > maximum)
        BadOption("Number out of range");
    return value;
}

void
Lab3Configure(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-help-lab3")) {
            printf("Usage: ./nachos [-rs seed] [-d flags] [-threads 1..64]\n"
                   "  [-barrier textbook|fixed] [-delay none|busy|sleep|ticks]\n"
                   "  [-ticks 1..100000] [-trace]\n"
                   "Default: 10 threads, fixed barrier, ticks delay 1000.\n"
                   "sleep delays each worker by one host second.\n");
            Exit(0);
        } else if (!strcmp(argv[i], "-trace")) {
            traceTicks = TRUE;
        } else if (!strcmp(argv[i], "-z")) {
        } else if (!strcmp(argv[i], "-d")) {
            if (i + 1 < argc) i++;
        } else {
            const char *option = argv[i];
            if (++i == argc) BadOption("Missing option value");
            const char *value = argv[i];
            if (!strcmp(option, "-rs")) {
                (void)Number(value, 0, 2147483647);
                randomTimer = TRUE;
            } else if (!strcmp(option, "-threads")) {
                nThreads = Number(value, 1, MaxThreads);
            } else if (!strcmp(option, "-ticks")) {
                nTicks = Number(value, 1, 100000);
            } else if (!strcmp(option, "-barrier")) {
                if (!strcmp(value, "textbook")) barrierMode = BarrierTextbook;
                else if (!strcmp(value, "fixed")) barrierMode = BarrierFixed;
                else BadOption("Unknown barrier mode");
            } else if (!strcmp(option, "-delay")) {
                int j;
                for (j = 0; j < 4; j++)
                    if (!strcmp(value, delayNames[j])) break;
                if (j == 4) BadOption("Unknown delay mode");
                delayMode = (DelayMode)j;
            } else {
                BadOption("Unknown option");
            }
        }
    }
}

void
MakeTicks(int ticks)
{
    ASSERT(interrupt->getLevel() == IntOn);
    // 重新开中断会推进模拟时钟，定时器在到期后触发调度。
    for (int done = 0; done < ticks; done += SystemTick) {
        IntStatus old = interrupt->SetLevel(IntOff);
        (void)interrupt->SetLevel(old);
    }
}

static void
BeforeRendezvous()
{
    if (delayMode == DelayTicks) {
        MakeTicks(nTicks);
    } else if (delayMode == DelayBusy) {
        volatile unsigned int value = 0;
        for (int i = 0; i < nTicks * 1000; i++) value += (unsigned int)i;
    } else if (delayMode == DelaySleep) {
        Delay(1);
    }
}

static void
BarThread(_int which)
{
    BeforeRendezvous();
    printf("Thread %d rendezvous\n", (int)which);
    if (traceTicks)
        printf("[trace] thread=%d tick=%d\n", (int)which, stats->totalTicks);

    bool isLast = FALSE;
    mutex->P();
    count++;
    // 修正版在锁内保存判断结果，解锁后不再读共享计数。
    if (barrierMode == BarrierFixed) isLast = (count == nThreads);
    mutex->V();
    if (barrierMode == BarrierTextbook) isLast = (count == nThreads);

    if (isLast) {
        lastCount++;
        printf("Thread %d is the last\n", (int)which);
        barrier->V();
    }
    barrier->P();
    barrier->V();

    ASSERT(count == nThreads);
    printf("Thread %d critical point\n", (int)which);
    passed++;
    if (passed == nThreads)
        printf("[barrier] arrivals=%d passed=%d last=%d\n", count, passed, lastCount);
}

void
ThreadsBarrier()
{
    ASSERT(count == 0 && passed == 0);
    mutex = new Semaphore("mutex", 1);
    barrier = new Semaphore("barrier", 0);
    printf("[Lab3] threads=%d barrier=%s delay=%s ticks=%d timer=%s\n",
           nThreads, barrierMode == BarrierFixed ? "fixed" : "textbook",
           delayNames[delayMode], nTicks, randomTimer ? "random" : "off");

    for (int i = 0; i < nThreads; i++) {
        sprintf(threadNames[i], "bar-%d", i);
        Thread *thread = new Thread(threadNames[i]);
        thread->Fork(BarThread, i);
    }
}
