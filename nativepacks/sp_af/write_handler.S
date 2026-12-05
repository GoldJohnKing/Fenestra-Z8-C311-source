/* SPDX-License-Identifier: GPL-3.0-only */
/* sp_af mask write handler, slot 0x409B0000 + 0x4A0.
 *
 * AAPCS64: w0 and w1 propose photo and video values. x2 holds the bits
 * to keep from the live pair (photo low, video high). The old two-word
 * call frame has x2 = 0. The pair is naturally aligned and excludes the
 * preceding marker. Make one exclusive attempt so a concurrent settings
 * restore cannot be overwritten with stale bits. Return the filtered pair
 * in w0/w1 and the store status in the high word of x0. The caller retries
 * a failed store outside the native handler. */
    .section .text.sp_af_write_handler, "ax", %progbits
    .balign 4
    .global sp_af_write_handler
    .type sp_af_write_handler, %function
sp_af_write_handler:
    movz    x9, #0x5ff
    movk    x9, #0x6f1, lsl #32          /* legal bits in both domains */
    bfi     x0, x1, #32, #32
    bic     x0, x0, x2                   /* only the selected bits */
    movz    x11, #0x9d08
    movk    x11, #0x3d4, lsl #16
    movk    x11, #0xa, lsl #32           /* x11 = 0xA03D49D08, the photo mask word */
    ldaxr   x10, [x11]
    and     x10, x10, x2
    orr     x10, x10, x0
    and     x10, x10, x9
    stlxr   w12, x10, [x11]
    mov     w0, w10
    orr     x0, x0, x12, lsl #32
    lsr     x1, x10, #32
    ret
    .size sp_af_write_handler, . - sp_af_write_handler
