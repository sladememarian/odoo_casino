/** @odoo-module **/
import { Component } from "@odoo/owl";

const SUIT_GLYPH = { S: "♠", H: "♥", D: "♦", C: "♣" };

/**
 * A single playing card.
 * Props:
 *   rank: "A" | "2".."10" | "J" | "Q" | "K"
 *   suit: "S" | "H" | "D" | "C"
 *   faceDown: boolean
 *   small: boolean (compact size)
 */
export class PlayingCard extends Component {
    static template = "casino_base.PlayingCard";
    static props = {
        rank: { type: String, optional: true },
        suit: { type: String, optional: true },
        faceDown: { type: Boolean, optional: true },
        small: { type: Boolean, optional: true },
    };
    static defaultProps = { faceDown: false, small: false };

    get glyph() {
        return SUIT_GLYPH[this.props.suit] || "";
    }
    get isRed() {
        return this.props.suit === "H" || this.props.suit === "D";
    }
}
