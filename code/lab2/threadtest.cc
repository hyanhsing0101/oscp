// threadtest.cc 
//	Simple test case for the threads assignment.
//
//	Create two threads, and have them context switch
//	back and forth between themselves by calling Thread::Yield, 
//	to illustratethe inner workings of the thread system.
//
// Copyright (c) 1992-1993 The Regents of the University of California.
// All rights reserved.  See copyright.h for copyright notice and limitation 
// of liability and disclaimer of warranty provisions.

#include "copyright.h"
#include "system.h"
#include "synch.h"

static const char *caseNames[] = {
    "priority", "equal", "boundary", "single", "nonpreempt"
};
static int testCase = 0;
static bool yieldAfterLast = FALSE;
static bool highRan = FALSE;
static Semaphore *completed = NULL;

void
Lab2Configure(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-lab2")) {
            if (++i == argc) {
                fprintf(stderr, "-lab2 needs a case name. Use -help-lab2.\n");
                Exit(2);
            }
            int c;
            for (c = 0; c < 5; c++)
                if (!strcmp(argv[i], caseNames[c])) break;
            if (c == 5) {
                fprintf(stderr, "Unknown Lab2 case: %s\n", argv[i]);
                Exit(2);
            }
            testCase = c;
        } else if (!strcmp(argv[i], "-yield-all")) {
            yieldAfterLast = TRUE;
        } else if (!strcmp(argv[i], "-help-lab2")) {
            printf("Usage: ./nachos [-d t] [-rs seed] "
                   "[-lab2 priority|equal|boundary|single|nonpreempt] "
                   "[-yield-all]\n");
            printf("Default: priority. -yield-all restores the redundant "
                   "last Yield for comparison; it does not change priorities.\n");
            Exit(0);
        } else if (!strcmp(argv[i], "-rs")) {
            if (++i == argc) {
                fprintf(stderr, "-rs needs a seed.\n");
                Exit(2);
            }
        } else if (!strcmp(argv[i], "-d") && i + 1 < argc) {
            i++;
        }
    }
}

//----------------------------------------------------------------------
// SimpleThread
// 	Loop 5 times, yielding the CPU to another ready thread 
//	each iteration.
//
//	"which" is simply a number identifying the thread, for debugging
//	purposes.
//----------------------------------------------------------------------

void
SimpleThread(_int which)
{
    for (int num = 0; num < 5; num++) {
        printf("*** thread %d looped %d times, priority=%d\n",
               (int)which, num, currentThread->getPriority());
        // 最后一轮直接结束，避免再切回来只执行 Finish。
        if (yieldAfterLast || num < 4)
            currentThread->Yield();
    }
}

static void
HighThread(_int unused)
{
    highRan = TRUE;
    printf("[nonpreempt] high: running\n");
    completed->V();
}

static void
LowThread(_int unused)
{
    printf("[nonpreempt] low: before Fork\n");
    Thread *high = new Thread("high", 0);
    high->Fork(HighThread, 0);
    ASSERT(!highRan);
    printf("[nonpreempt] low: after Fork, high has not run\n");

    // 推进模拟时钟，检查高优先级线程就绪和定时器中断都不抢占。
    for (int i = 0; i < 100; i++) {
        IntStatus old = interrupt->SetLevel(IntOff);
        (void)interrupt->SetLevel(old);
        ASSERT(!highRan);
    }
    printf("[nonpreempt] low: after timer ticks, high has not run\n");
    printf("[nonpreempt] low: Yield\n");
    currentThread->Yield();
    ASSERT(highRan);
    printf("[nonpreempt] low: resumed after high\n");
    completed->V();
}

//----------------------------------------------------------------------
// ThreadTest
// 	Set up a ping-pong between two threads, by forking a thread 
//	to call SimpleThread, and then calling SimpleThread ourselves.
//----------------------------------------------------------------------

void
ThreadTest()
{
    DEBUG('t', "Entering Lab2 ThreadTest\n");
    printf("[Lab2] case=%s, yield=%s, priority 0(high)..99(low)\n",
           caseNames[testCase], yieldAfterLast ? "all" : "skip-last");

    if (testCase == 4) {
        completed = new Semaphore("completed", 0);
        Thread *low = new Thread("low", 50);
        low->Fork(LowThread, 0);
        completed->P();
        completed->P();
        delete completed;
        completed = NULL;
        printf("[nonpreempt] PASS\n");
        return;
    }
    if (testCase == 3) {
        SimpleThread(0); // 就绪队列为空时，Yield 不切换。
        return;
    }

    Thread *t1 = new Thread("t1");
    Thread *t2 = new Thread("t2");
    Thread *t3 = new Thread("t3");
    if (testCase == 0) {
        t1->setPriority(1);
        t2->setPriority(2);
        t3->setPriority(3);
    } else if (testCase == 2) {
        t1->setPriority(99);
        t2->setPriority(0);
    }
    // 同优先级按入队顺序运行。
    t1->Fork(SimpleThread, 1);
    t2->Fork(SimpleThread, 2);
    t3->Fork(SimpleThread, 3);
    SimpleThread(0);
}
