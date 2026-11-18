import SwiftUI

/// The same palette the web and phone builds use: cool paper and ink, pine for
/// the return you can reach, a desaturated sibling for the tail so it reads as
/// the same money placed out of reach, neutral for the house and state cut.
/// Semantic amber and red are kept separate from the accent.
enum Theme {

    static func dynamic(light: UInt, dark: UInt) -> Color {
        Color(UIColor { traits in
            UIColor(rgb: traits.userInterfaceStyle == .dark ? dark : light)
        })
    }

    static let paper = dynamic(light: 0xF5F5F1, dark: 0x10151A)
    static let raised = dynamic(light: 0xFFFFFF, dark: 0x171E25)
    static let sunk = dynamic(light: 0xECEDE7, dark: 0x0A0E12)

    static let ink = dynamic(light: 0x131C26, dark: 0xE6E8E4)
    static let ink2 = dynamic(light: 0x4A5560, dark: 0xA3ACB4)
    static let ink3 = dynamic(light: 0x78828C, dark: 0x79838C)

    static let rule = dynamic(light: 0xDCDDD7, dark: 0x283038)

    static let reach = dynamic(light: 0x2E6B5E, dark: 0x57AE95)
    static let tail = dynamic(light: 0x9DB3AC, dark: 0x4E766C)
    static let edge = dynamic(light: 0xCFCEC5, dark: 0x2B333B)

    static let warn = dynamic(light: 0x9A5B14, dark: 0xD69A4E)
    static let warnBg = dynamic(light: 0xF4E8D6, dark: 0x33281A)
    static let bad = dynamic(light: 0x93242A, dark: 0xD9767B)
    static let badBg = dynamic(light: 0xF3DEDE, dark: 0x331E20)

    /// Figures are monospaced throughout so columns of digits line up.
    static func mono(_ size: CGFloat, _ weight: Font.Weight = .regular) -> Font {
        .system(size: size, weight: weight, design: .monospaced)
    }
}

extension UIColor {
    convenience init(rgb: UInt) {
        self.init(
            red: CGFloat((rgb >> 16) & 0xFF) / 255,
            green: CGFloat((rgb >> 8) & 0xFF) / 255,
            blue: CGFloat(rgb & 0xFF) / 255,
            alpha: 1
        )
    }
}

// MARK: - Formatting

enum Fmt {
    static func money(_ value: Double, decimals: Int = 0) -> String {
        let n = NSNumber(value: value)
        let f = NumberFormatter()
        f.numberStyle = .currency
        f.currencyCode = "USD"
        f.maximumFractionDigits = decimals
        f.minimumFractionDigits = decimals
        return f.string(from: n) ?? "$0"
    }

    static func percent(_ value: Double, decimals: Int = 1) -> String {
        String(format: "%.\(decimals)f%%", value * 100)
    }

    static func count(_ value: Int) -> String {
        value.formatted(.number.grouping(.automatic))
    }

    /// 1,334,991 -> 1.3M. Keeps odds inside a narrow column.
    static func brief(_ value: Double) -> String {
        let n = value.rounded()
        switch n {
        case 1_000_000...:
            let m = n / 1_000_000
            return String(format: n >= 10_000_000 ? "%.0fM" : "%.1fM", m)
                .replacingOccurrences(of: ".0M", with: "M")
        case 10_000...:
            return String(format: "%.0fK", n / 1_000)
        case 1_000...:
            return String(format: "%.1fK", n / 1_000)
                .replacingOccurrences(of: ".0K", with: "K")
        default:
            return count(Int(n))
        }
    }
}
