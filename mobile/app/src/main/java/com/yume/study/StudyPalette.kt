package com.yume.study

import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.ui.graphics.Color

internal enum class StudyPalette(val title: String, private val light: PaletteColors, private val dark: PaletteColors) {
    Paper("纸白",
        PaletteColors(0xFFFAF8F3, 0xFFF4F1E9, 0xFFE3E9EE, 0xFF272B2F, 0xFF626761, 0xFFE1DBCF, 0xFF355877),
        PaletteColors(0xFF202121, 0xFF292B2A, 0xFF2E4050, 0xFFE7E7E2, 0xFFAFB7B0, 0xFF404443, 0xFF9FC2E0)),
    Sage("苔绿",
        PaletteColors(0xFFF7F8F4, 0xFFEDF2EA, 0xFFDCE9DE, 0xFF262E28, 0xFF526354, 0xFFD9E2D7, 0xFF41644E),
        PaletteColors(0xFF1E231F, 0xFF272E29, 0xFF34483B, 0xFFE1EAE3, 0xFFAEBEB1, 0xFF404C43, 0xFFA7CBB0)),
    Slate("石板蓝",
        PaletteColors(0xFFF8FAFD, 0xFFEEF2F8, 0xFFE0E7F2, 0xFF252B35, 0xFF596579, 0xFFDCE2EB, 0xFF526785),
        PaletteColors(0xFF1F2229, 0xFF292F39, 0xFF354258, 0xFFE2E8F1, 0xFFAEBACA, 0xFF414A58, 0xFFAEC1DF)),
    Tea("茶褐",
        PaletteColors(0xFFFBF7EF, 0xFFF3EBDF, 0xFFEFE1CE, 0xFF302820, 0xFF685747, 0xFFE1D4C1, 0xFF806040),
        PaletteColors(0xFF25211D, 0xFF312A23, 0xFF46372A, 0xFFEEE6DC, 0xFFC0AD9A, 0xFF463A30, 0xFFD9BA98)),
    Sakura("樱粉",
        PaletteColors(0xFFFCF8F8, 0xFFF7EFF1, 0xFFF1E2E9, 0xFF30262D, 0xFF6B5661, 0xFFE9DCE0, 0xFF965567),
        PaletteColors(0xFF262025, 0xFF342A32, 0xFF47323F, 0xFFEFE4EA, 0xFFC2ACB9, 0xFF493942, 0xFFE1A9BD)),;

    fun accent(darkMode: Boolean) = Color((if (darkMode) dark else light).accent)

    fun scheme(darkMode: Boolean): androidx.compose.material3.ColorScheme {
        val colors = if (darkMode) dark else light
        val defaults = if (darkMode) darkColorScheme() else lightColorScheme()
        val page = Color(colors.page)
        val surface = Color(colors.surface)
        val pick = Color(colors.pick)
        val ink = Color(colors.ink)
        val accent = Color(colors.accent)
        return defaults.copy(
            primary = accent, onPrimary = page, primaryContainer = pick, onPrimaryContainer = ink,
            secondary = accent, onSecondary = page, secondaryContainer = pick, onSecondaryContainer = ink,
            tertiary = accent, onTertiary = page, tertiaryContainer = pick, onTertiaryContainer = ink,
            background = page, onBackground = ink, surface = page, onSurface = ink,
            surfaceVariant = surface, onSurfaceVariant = Color(colors.muted),
            surfaceContainerLowest = page, surfaceContainerLow = surface, surfaceContainer = surface,
            surfaceContainerHigh = surface, surfaceContainerHighest = pick,
            outline = Color(colors.muted), outlineVariant = Color(colors.line), surfaceTint = accent,
        )
    }
}

internal data class PaletteColors(
    val page: Long, val surface: Long, val pick: Long, val ink: Long,
    val muted: Long, val line: Long, val accent: Long,
)
