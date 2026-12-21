// A class list from its parts, leaving out the ones that are off: cx("pick", open && "open", className).
export const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(" ");
