import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// LK EA BOT brand theme — premium dark navy with gold/cyan accents,
/// in the style of a professional trading app.
class AppColors {
  static const Color navy = Color(0xFF0A0E1A);
  static const Color navyCard = Color(0xFF131A2E);
  static const Color navyElevated = Color(0xFF1C2540);
  static const Color gold = Color(0xFFE8B84B);
  static const Color cyan = Color(0xFF2CD3E1);
  static const Color blue = Color(0xFF2E7BFF);
  static const Color green = Color(0xFF26C281);
  static const Color red = Color(0xFFF0506E);
  static const Color textHigh = Color(0xFFF2F5FF);
  static const Color textMid = Color(0xFF9AA6C4);
  static const Color textLow = Color(0xFF5E6a88);
  static const Color border = Color(0xFF26304C);
}

ThemeData buildAppTheme() {
  final base = ThemeData.dark(useMaterial3: true);
  final textTheme = GoogleFonts.interTextTheme(base.textTheme).apply(
    bodyColor: AppColors.textHigh,
    displayColor: AppColors.textHigh,
  );

  return base.copyWith(
    scaffoldBackgroundColor: AppColors.navy,
    colorScheme: const ColorScheme.dark(
      primary: AppColors.gold,
      secondary: AppColors.cyan,
      surface: AppColors.navyCard,
      error: AppColors.red,
    ),
    textTheme: textTheme,
    appBarTheme: AppBarTheme(
      backgroundColor: AppColors.navy,
      elevation: 0,
      centerTitle: false,
      titleTextStyle: GoogleFonts.inter(
        color: AppColors.textHigh,
        fontSize: 20,
        fontWeight: FontWeight.w700,
      ),
      iconTheme: const IconThemeData(color: AppColors.textHigh),
    ),
    cardTheme: CardThemeData(
      color: AppColors.navyCard,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(18),
        side: const BorderSide(color: AppColors.border),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: AppColors.navyElevated,
      hintStyle: const TextStyle(color: AppColors.textLow),
      labelStyle: const TextStyle(color: AppColors.textMid),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: AppColors.border),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: AppColors.border),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: AppColors.cyan, width: 1.5),
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: AppColors.gold,
        foregroundColor: AppColors.navy,
        elevation: 0,
        padding: const EdgeInsets.symmetric(vertical: 16),
        textStyle: GoogleFonts.inter(fontSize: 16, fontWeight: FontWeight.w700),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
        ),
      ),
    ),
  );
}

/// Reusable gradient for premium panels / headers.
const kBrandGradient = LinearGradient(
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
  colors: [AppColors.navyElevated, AppColors.navyCard],
);
