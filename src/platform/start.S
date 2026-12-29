.syntax unified
.arm
.text
.global _start
_start:
    mov r0, sp
    bl entry
    mov r7, #1
    svc #0
    udf #0

/* Linux EABI, up to four arguments. Preserve callee-saved registers. */
.global syscall4
syscall4:
    push {r7, lr}
    mov r7, r0
    mov r0, r1
    mov r1, r2
    mov r2, r3
    ldr r3, [sp, #8]
    svc #0
    pop {r7, pc}
