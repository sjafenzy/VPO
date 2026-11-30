(function () {
    const PREFIX = "+375 (";
    const MIN_EDIT_POS = PREFIX.length;

    function formatFromDigits(digits) {
        const c = (i) => (digits[i] !== undefined ? digits[i] : " ");
        return `+375 (${c(0)}${c(1)}) ${c(2)}${c(3)}${c(4)}-${c(5)}${c(6)}-${c(7)}${c(8)}`;
    }

    function extractDigits(value) {
        let digits = value.replace(/\D/g, "");
        if (digits.startsWith("375")) {
            digits = digits.slice(3);
        }
        return digits.slice(0, 9);
    }

    function initPhoneInput(input) {
        let digits = extractDigits(input.value);

        function render() {
            input.value = formatFromDigits(digits);
            input.setSelectionRange(input.value.length, input.value.length);
        }

        render();

        input.addEventListener("keydown", (event) => {
            if (event.ctrlKey || event.metaKey || event.altKey) {
                return;
            }

            if (event.key === "Backspace") {
                event.preventDefault();
                digits = digits.slice(0, -1);
                render();
                return;
            }

            if (event.key === "Delete") {
                event.preventDefault();
                return;
            }

            if (/^\d$/.test(event.key)) {
                event.preventDefault();
                if (digits.length < 9) {
                    digits += event.key;
                    render();
                }
                return;
            }

            if (event.key.length === 1) {
                event.preventDefault();
            }
        });

        input.addEventListener("paste", (event) => {
            event.preventDefault();
            const pasted = (event.clipboardData.getData("text") || "").replace(/\D/g, "");
            let normalized = pasted;
            if (normalized.startsWith("375")) {
                normalized = normalized.slice(3);
            }
            digits = (digits + normalized).slice(0, 9);
            render();
        });

        input.addEventListener("click", () => {
            const pos = Math.max(input.value.length, MIN_EDIT_POS);
            input.setSelectionRange(pos, pos);
        });

        input.addEventListener("focus", () => {
            const pos = Math.max(input.value.length, MIN_EDIT_POS);
            input.setSelectionRange(pos, pos);
        });

        input.addEventListener("beforeinput", (event) => {
            if (event.inputType === "deleteContentBackward" || event.inputType === "deleteContentForward") {
                event.preventDefault();
            }
        });
    }

    document.addEventListener("DOMContentLoaded", () => {
        document.querySelectorAll(".js-by-phone").forEach(initPhoneInput);
    });
})();
