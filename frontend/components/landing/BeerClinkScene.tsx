"use client";

import { useLocale } from "@/components/members/context/locale-context";

import React, { useId } from "react";
import styles from "./BeerClinkScene.module.css";

interface BeerClinkSceneProps {
  className?: string;
}

export function BeerClinkScene({ className = "" }: BeerClinkSceneProps) {
  const { t } = useLocale();
  const baseId = useId().replace(/:/g, "");
  const beerGradLeftId = `beer-grad-l-${baseId}`;
  const beerGradRightId = `beer-grad-r-${baseId}`;
  const glassShineId = `glass-shine-${baseId}`;
  const leftCavityClipId = `left-cavity-${baseId}`;
  const rightCavityClipId = `right-cavity-${baseId}`;

  return (
    <div className={`beer-scene-root ${styles.sceneRoot} ${className}`} aria-hidden="true">
      <svg
        className={`beer-clink-svg ${styles.svg}`}
        viewBox="0 0 600 320"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          {/* Rich Bavarian Amber Beer Gradients */}
          <linearGradient id={beerGradLeftId} x1="0.1" y1="0" x2="0.8" y2="1">
            <stop offset="0%" stopColor="#FEF08A" />
            <stop offset="15%" stopColor="#F59E0B" />
            <stop offset="65%" stopColor="#D97706" />
            <stop offset="100%" stopColor="#78350F" />
          </linearGradient>

          <linearGradient id={beerGradRightId} x1="0.9" y1="0" x2="0.2" y2="1">
            <stop offset="0%" stopColor="#FEF08A" />
            <stop offset="15%" stopColor="#F59E0B" />
            <stop offset="65%" stopColor="#D97706" />
            <stop offset="100%" stopColor="#78350F" />
          </linearGradient>

          {/* Crystalline Glass Reflection Luster */}
          <linearGradient id={glassShineId} x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.8" />
            <stop offset="30%" stopColor="#FFFFFF" stopOpacity="0.15" />
            <stop offset="70%" stopColor="#FFFFFF" stopOpacity="0.05" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.6" />
          </linearGradient>

          {/* Left Mug Inner Liquid Cavity Clip */}
          <clipPath id={leftCavityClipId}>
            <path d="M 166 112 L 244 112 C 247 160, 245 225, 240 256 C 237 262, 173 262, 170 256 C 165 225, 163 160, 166 112 Z" />
          </clipPath>

          {/* Right Mug Inner Liquid Cavity Clip */}
          <clipPath id={rightCavityClipId}>
            <path d="M 356 112 L 434 112 C 437 160, 435 225, 430 256 C 427 262, 363 262, 360 256 C 355 225, 353 160, 356 112 Z" />
          </clipPath>
        </defs>

        {/* =================================================================
            BACKGROUND LAYER 1: DRAMATIC "BAY NẮP" BEER SPLASH WAVES
            (Nằm ở lớp nền sau cùng, bắn toả cung tròn từ kẽ hai vại bia)
            ================================================================= */}
        <g className="beer-pop-splash" opacity="0">
          {/* --- LEFT OUTWARD SPLASH ARC (Vệt bia vọt lên cao lượn sang trái) --- */}
          <path
            d="M 292 108 C 285 75, 252 42, 206 46 C 196 47, 188 56, 196 64 C 230 62, 268 86, 282 114 Z"
            className={styles.popSplashWave}
          />
          {/* Cresting foam clouds at left splash tip */}
          <circle cx="204" cy="48" r="7.5" className={styles.popSplashFoam} />
          <circle cx="192" cy="58" r="6" className={styles.popSplashFoam} />
          <circle cx="218" cy="46" r="5.5" className={styles.popSplashFoam} />
          {/* Gleaming golden highlight on wave curve */}
          <path
            d="M 284 102 C 275 72, 245 48, 212 50"
            className={styles.popSplashHighlight}
            stroke="#FEF08A"
            strokeWidth="2.2"
            strokeLinecap="round"
            fill="none"
          />
          {/* Flying foam droplet beads */}
          <circle cx="178" cy="50" r="3.5" className={styles.popSplashWave} />
          <circle cx="172" cy="66" r="3" className={styles.popSplashFoam} />

          {/* --- RIGHT OUTWARD SPLASH ARC (Vệt bia vọt lên cao lượn sang phải) --- */}
          <path
            d="M 308 108 C 315 75, 348 42, 394 46 C 404 47, 412 56, 404 64 C 370 62, 332 86, 318 114 Z"
            className={styles.popSplashWave}
          />
          {/* Cresting foam clouds at right splash tip */}
          <circle cx="396" cy="48" r="7.5" className={styles.popSplashFoam} />
          <circle cx="408" cy="58" r="6" className={styles.popSplashFoam} />
          <circle cx="382" cy="46" r="5.5" className={styles.popSplashFoam} />
          {/* Gleaming golden highlight on wave curve */}
          <path
            d="M 316 102 C 325 72, 355 48, 388 50"
            className={styles.popSplashHighlight}
            stroke="#FEF08A"
            strokeWidth="2.2"
            strokeLinecap="round"
            fill="none"
          />
          {/* Flying foam droplet beads */}
          <circle cx="422" cy="50" r="3.5" className={styles.popSplashWave} />
          <circle cx="428" cy="66" r="3" className={styles.popSplashFoam} />
        </g>

        {/* =================================================================
            BACKGROUND LAYER 2: COMIC POP-ART "DZÔ!!!!!" EXPLOSION & 3D TYPOGRAPHY
            (Nằm ở layer phía sau hai vại bia để tạo chiều sâu tiền cảnh)
            ================================================================= */}
        <g transform="translate(300, 44)">
          <g className={`beer-pop-explosion ${styles.popExplosion}`} opacity="0">
            {/* Speed & Action Impact Lines */}
            <line x1="-120" y1="-25" x2="-155" y2="-38" className={styles.popActionLine} />
            <line x1="-115" y1="15" x2="-150" y2="25" className={styles.popActionLine} />
            <line x1="-80" y1="-55" x2="-105" y2="-78" className={styles.popActionLine} />
            <line x1="120" y1="-25" x2="155" y2="-38" className={styles.popActionLine} />
            <line x1="115" y1="15" x2="150" y2="25" className={styles.popActionLine} />
            <line x1="80" y1="-55" x2="105" y2="-78" className={styles.popActionLine} />
            <line x1="-30" y1="-60" x2="-40" y2="-84" className={styles.popActionLine} />
            <line x1="30" y1="-60" x2="40" y2="-84" className={styles.popActionLine} />

            {/* Comic Speed Dots */}
            <circle cx="-135" cy="-15" r="2.6" className={styles.popSpeedDot} />
            <circle cx="135" cy="-15" r="2.6" className={styles.popSpeedDot} />
            <circle cx="-95" cy="-45" r="2.4" className={styles.popSpeedDot} />
            <circle cx="95" cy="-45" r="2.4" className={styles.popSpeedDot} />

            {/* Stylized Corner Smoke Puffs */}
            <circle cx="-85" cy="8" r="16" className={styles.popCloud} />
            <circle cx="85" cy="8" r="16" className={styles.popCloud} />
            <circle cx="-65" cy="-35" r="14" className={styles.popCloud} />
            <circle cx="65" cy="-35" r="14" className={styles.popCloud} />

            {/* Asymmetrical Dynamic Comic Blast Starburst (Ngoại vi đỏ, lõi vàng) */}
            {/* Outer Red Starburst */}
            <polygon
              points="
                0,-58 18,-38 44,-52 38,-30 66,-36 54,-14 80,-10 62,8 84,24 58,28
                64,50 42,42 34,62 14,48 0,66 -14,48 -34,62 -42,42 -64,50 -58,28
                -84,24 -62,8 -80,-10 -54,-14 -66,-36 -38,-30 -44,-52 -18,-38
              "
              className={styles.popStarOuter}
            />

            {/* Inner Golden Yellow Starburst */}
            <polygon
              points="
                0,-46 14,-30 35,-42 30,-24 53,-28 43,-11 64,-8 49,6 67,19 46,22
                51,40 33,33 27,49 11,38 0,52 -11,38 -27,49 -33,33 -51,40 -46,22
                -67,19 -49,6 -64,-8 -43,-11 -53,-28 -30,-24 -35,-42 -14,-30
              "
              className={styles.popStarInner}
            />

            {/* Little Action Starlets */}
            <polygon points="-105,-32 -103,-27 -97,-26 -101,-22 -100,-16 -105,-20 -110,-16 -109,-22 -113,-26 -107,-27" className={styles.popMiniStar} />
            <polygon points="105,-32 107,-27 113,-26 109,-22 110,-16 105,-20 100,-16 101,-22 97,-26 103,-27" className={styles.popMiniStar} />

            {/* =============================================================
                3D COMIC TYPOGRAPHY: "DZÔ!!!!!"
                ============================================================= */}
            <g className="beer-pop-text" transform="translate(0, 12)">
              {/* 3D Deep Extrusion Drop Shadows */}
              <text
                x="3"
                y="6"
                textAnchor="middle"
                className={styles.popTextExtrusion}
                style={{
                  fontFamily: "Outfit, system-ui, -apple-system, sans-serif",
                  fontWeight: 900,
                  fontSize: "40px",
                  letterSpacing: "0.03em",
                  fontStyle: "italic",
                }}
              > {t("landing.celebration.cheers")} </text>

              {/* Bold Comic Ink Stroke */}
              <text
                x="0"
                y="0"
                textAnchor="middle"
                style={{
                  fontFamily: "Outfit, system-ui, -apple-system, sans-serif",
                  fontWeight: 900,
                  fontSize: "40px",
                  letterSpacing: "0.03em",
                  fontStyle: "italic",
                  stroke: "#13273A",
                  strokeWidth: "7px",
                  strokeLinejoin: "round",
                  strokeLinecap: "round",
                  fill: "#13273A",
                }}
              > {t("landing.celebration.cheers")} </text>

              {/* Brilliant Crisp Face Fill */}
              <text
                x="0"
                y="0"
                textAnchor="middle"
                style={{
                  fontFamily: "Outfit, system-ui, -apple-system, sans-serif",
                  fontWeight: 900,
                  fontSize: "40px",
                  letterSpacing: "0.03em",
                  fontStyle: "italic",
                  fill: "#FFFFFF",
                }}
              > {t("landing.celebration.cheers")} </text>

              {/* Red Pop-Art Accents on the Exclamation Marks */}
              <text
                x="0"
                y="0"
                textAnchor="middle"
                style={{
                  fontFamily: "Outfit, system-ui, -apple-system, sans-serif",
                  fontWeight: 900,
                  fontSize: "40px",
                  letterSpacing: "0.03em",
                  fontStyle: "italic",
                  fill: "#FF3B30",
                  clipPath: "inset(0 0 0 62%)",
                }}
              > {t("landing.celebration.cheers")} </text>
            </g>
          </g>
        </g>

        {/* =================================================================
            LEFT ARM & BEER STEIN (Mint sleeve, warm natural skin)
            ================================================================= */}
        <g className="beer-arm-left" style={{ transformOrigin: "60px 270px" }}>
          {/* Arm & Sleeve with natural comic folds */}
          <path
            d="M -30 295 C 15 260, 48 245, 80 224 L 104 248 C 55 292, 20 315, -10 330 Z"
            className={styles.sleeveLeft}
          />
          {/* Fold shading on sleeve */}
          <path
            d="M 12 280 C 45 258, 68 240, 80 224 L 90 234 C 60 270, 32 292, 12 302 Z"
            className={styles.sleeveLeftShadow}
          />
          {/* Emerald cuff */}
          <path
            d="M 78 222 C 84 216, 96 222, 99 228 L 110 242 C 106 250, 94 248, 90 244 Z"
            className={styles.cuffLeft}
          />

          {/* Continuous Forearm & Wrist extending smoothly to the hand */}
          <path
            d="M 88 225 C 96 210, 102 195, 110 185 C 114 180, 122 182, 120 196 C 118 212, 112 232, 102 242 Z"
            className={styles.skinLeft}
          />

          {/* Mug assembly — pivots around wrist */}
          <g className="beer-mug-left" style={{ transformOrigin: "148px 202px" }}>
            {/* Sturdy Glass Handle */}
            <path
              d="M 163 135 C 105 135, 100 222, 163 224 C 165 214, 165 204, 163 196 C 124 194, 126 156, 163 152 Z"
              className={styles.inkOutline}
              fill="rgba(255, 255, 255, 0.45)"
            />
            {/* Handle highlight rim */}
            <path
              d="M 154 142 C 114 144, 112 210, 150 216"
              stroke="#FFFFFF"
              strokeWidth="2.5"
              strokeLinecap="round"
              fill="none"
              opacity="0.8"
            />

            {/* Back Glass Wall & Base */}
            <path
              d="M 163 108 L 247 108 L 243 252 C 241 264, 233 270, 222 270 L 188 270 C 177 270, 169 264, 167 252 Z"
              fill="rgba(255, 255, 255, 0.28)"
            />

            {/* Liquid inside Left Mug (Clipped) */}
            <g clipPath={`url(#${leftCavityClipId})`}>
              <g className="beer-liquid-left" style={{ transformOrigin: "205px 185px" }}>
                {/* Flowing amber beer body */}
                <rect x="150" y="112" width="110" height="154" fill={`url(#${beerGradLeftId})`} />
                {/* Deep Bavarian malt shadow at base */}
                <ellipse cx="205" cy="246" rx="36" ry="14" fill="#5A2306" opacity="0.45" />
                {/* Radiant golden liquid glow */}
                <ellipse cx="205" cy="154" rx="38" ry="16" fill="#FEF08A" opacity="0.38" />

                {/* Vertical Faceted Glass Dimple Channels */}
                <line x1="184" y1="120" x2="182" y2="250" stroke="#FFFFFF" strokeWidth="3" opacity="0.25" strokeLinecap="round" />
                <line x1="205" y1="120" x2="205" y2="252" stroke="#FFFFFF" strokeWidth="4" opacity="0.35" strokeLinecap="round" />
                <line x1="226" y1="120" x2="228" y2="250" stroke="#FFFFFF" strokeWidth="3" opacity="0.25" strokeLinecap="round" />

                {/* Sparkling Carbonation Bubbles */}
                <circle cx="178" cy="232" r="2.2" fill="#FEF3C7" opacity="0.75" />
                <circle cx="188" cy="208" r="2.8" fill="#FFFFFF" opacity="0.85" />
                <circle cx="196" cy="228" r="1.8" fill="#FEF3C7" opacity="0.65" />
                <circle cx="214" cy="214" r="2.6" fill="#FFFFFF" opacity="0.8" />
                <circle cx="226" cy="226" r="2.2" fill="#FEF3C7" opacity="0.75" />
                <circle cx="184" cy="176" r="2.4" fill="#FFFFFF" opacity="0.9" />
                <circle cx="206" cy="186" r="1.8" fill="#FEF3C7" opacity="0.7" />
                <circle cx="218" cy="164" r="2.8" fill="#FFFFFF" opacity="0.95" />
              </g>
            </g>

            {/* Permanent Creamy Foam Collar (remains on beer rim even when top cap erupts) */}
            <path
              d="M 166 112 C 166 122, 178 126, 192 124 C 206 122, 220 126, 234 123 C 242 121, 244 116, 244 112 Z"
              className={styles.foamCollar}
            />

            {/* Solid Crystalline Stein Glass Base */}
            <path
              d="M 167 252 L 243 252 L 241 268 C 240 274, 233 278, 222 278 L 188 278 C 177 278, 170 274, 169 268 Z"
              fill="rgba(255, 255, 255, 0.35)"
              className={styles.inkOutline}
            />
            {/* Cut flutes on base */}
            <line x1="185" y1="254" x2="183" y2="274" stroke="#13273A" strokeWidth="2.2" opacity="0.45" strokeLinecap="round" />
            <line x1="205" y1="254" x2="205" y2="274" stroke="#13273A" strokeWidth="2.5" opacity="0.55" strokeLinecap="round" />
            <line x1="225" y1="254" x2="227" y2="274" stroke="#13273A" strokeWidth="2.2" opacity="0.45" strokeLinecap="round" />

            {/* Stein Outer Body Glass Outline */}
            <path
              d="M 163 108 L 247 108 L 243 252 C 241 264, 233 270, 222 270 L 188 270 C 177 270, 169 264, 167 252 Z"
              className={styles.inkOutline}
              fill="none"
            />

            {/* Glass Surface Vertical Glints */}
            <path d="M 171 116 L 176 116 L 173 248 L 169 248 Z" className={styles.glassHighlight} />
            <path d="M 238 118 L 242 118 L 238 248 L 235 248 Z" className={styles.glassHighlight} opacity="0.5" />

            {/* Oval Glass Rim */}
            <ellipse cx="205" cy="108" rx="42" ry="5.5" stroke="#13273A" strokeWidth="2.6" fill="none" />

            {/* Pillowy Creamy Foam Head (Bọt kem nảy tung khi va chạm) */}
            <g className="beer-foam-left" style={{ transformOrigin: "205px 108px" }}>
              {/* Foam Multi-lobed Cap */}
              <path
                d="M 158 112 C 153 98, 168 90, 180 92 C 188 80, 206 78, 218 88 C 228 78, 246 82, 252 96 C 259 104, 254 118, 248 124 C 238 128, 224 124, 212 126 C 198 128, 182 124, 170 126 C 162 126, 156 120, 158 112 Z"
                className={styles.foamBody}
              />
              {/* Foam Contour Swirls */}
              <path d="M 174 100 C 180 94, 192 94, 198 100" stroke="#13273A" strokeWidth="2" strokeLinecap="round" fill="none" />
              <path d="M 208 96 C 216 90, 228 92, 234 100" stroke="#13273A" strokeWidth="2" strokeLinecap="round" fill="none" />
              <ellipse cx="190" cy="96" rx="6" ry="4" className={styles.foamHighlight} />
              <ellipse cx="218" cy="94" rx="7" ry="4.5" className={styles.foamHighlight} />
              <ellipse cx="238" cy="100" rx="5" ry="3.5" className={styles.foamHighlight} />

              {/* Seductive foam drip cascading on the outer rim */}
              <path
                d="M 246 110 C 250 112, 253 118, 253 125 C 253 132, 248 135, 244 130 C 242 126, 242 116, 246 110 Z"
                className={styles.foamBody}
              />
            </g>

            {/* =============================================================
                NATURAL CARTOON HAND (Firmly Grasping the Handle Bar)
                ============================================================= */}
            {/* Palm meat wrapped securely around the outer bar */}
            <path
              d="M 104 165 C 104 155, 114 150, 122 152 C 122 176, 120 198, 114 212 C 106 206, 102 190, 104 165 Z"
              className={styles.skinLeft}
            />

            {/* Thumb resting comfortably on upper handle curve */}
            <path
              d="M 116 142 C 124 138, 138 140, 142 148 C 142 154, 134 158, 122 156 Z"
              className={styles.skinLeft}
            />

            {/* 4 Chunky Fingers securely clasping the handle bar */}
            {/* Index Finger */}
            <path
              d="M 108 156 C 118 152, 132 154, 136 160 C 136 167, 124 170, 112 168 Z"
              className={styles.skinLeft}
            />
            {/* Middle Finger */}
            <path
              d="M 106 170 C 118 166, 134 168, 138 174 C 138 181, 124 184, 110 182 Z"
              className={styles.skinLeft}
            />
            {/* Ring Finger */}
            <path
              d="M 108 184 C 118 180, 132 182, 136 188 C 136 195, 124 198, 110 196 Z"
              className={styles.skinLeft}
            />
            {/* Pinky Finger */}
            <path
              d="M 110 198 C 120 194, 130 196, 134 202 C 134 208, 122 211, 112 208 Z"
              className={styles.skinLeft}
            />
          </g>
        </g>

        {/* =================================================================
            RIGHT ARM & BEER STEIN (Lavender sleeve, warm natural skin)
            ================================================================= */}
        <g className="beer-arm-right" style={{ transformOrigin: "540px 270px" }}>
          {/* Arm & Sleeve with natural comic folds */}
          <path
            d="M 630 295 C 585 260, 552 245, 520 224 L 496 248 C 545 292, 580 315, 610 330 Z"
            className={styles.sleeveRight}
          />
          {/* Fold shading on sleeve */}
          <path
            d="M 588 280 C 555 258, 532 240, 520 224 L 510 234 C 540 270, 568 292, 588 302 Z"
            className={styles.sleeveRightShadow}
          />
          {/* Royal purple cuff */}
          <path
            d="M 522 222 C 516 216, 504 222, 501 228 L 490 242 C 494 250, 506 248, 510 244 Z"
            className={styles.cuffRight}
          />

          {/* Continuous Forearm & Wrist extending smoothly to the hand */}
          <path
            d="M 512 225 C 504 210, 498 195, 490 185 C 486 180, 478 182, 480 196 C 482 212, 488 232, 498 242 Z"
            className={styles.skinRight}
          />

          {/* Mug assembly — pivots around wrist */}
          <g className="beer-mug-right" style={{ transformOrigin: "452px 202px" }}>
            {/* Sturdy Glass Handle */}
            <path
              d="M 437 135 C 495 135, 500 222, 437 224 C 435 214, 435 204, 437 196 C 476 194, 474 156, 437 152 Z"
              className={styles.inkOutline}
              fill="rgba(255, 255, 255, 0.45)"
            />
            {/* Handle highlight rim */}
            <path
              d="M 446 142 C 486 144, 488 210, 450 216"
              stroke="#FFFFFF"
              strokeWidth="2.5"
              strokeLinecap="round"
              fill="none"
              opacity="0.8"
            />

            {/* Back Glass Wall & Base */}
            <path
              d="M 437 108 L 353 108 L 357 252 C 359 264, 367 270, 378 270 L 412 270 C 423 270, 431 264, 433 252 Z"
              fill="rgba(255, 255, 255, 0.28)"
            />

            {/* Liquid inside Right Mug (Clipped) */}
            <g clipPath={`url(#${rightCavityClipId})`}>
              <g className="beer-liquid-right" style={{ transformOrigin: "395px 185px" }}>
                {/* Flowing amber beer body */}
                <rect x="340" y="112" width="110" height="154" fill={`url(#${beerGradRightId})`} />
                {/* Deep Bavarian malt shadow at base */}
                <ellipse cx="395" cy="246" rx="36" ry="14" fill="#5A2306" opacity="0.45" />
                {/* Radiant golden liquid glow */}
                <ellipse cx="395" cy="154" rx="38" ry="16" fill="#FEF08A" opacity="0.38" />

                {/* Vertical Faceted Glass Dimple Channels */}
                <line x1="416" y1="120" x2="418" y2="250" stroke="#FFFFFF" strokeWidth="3" opacity="0.25" strokeLinecap="round" />
                <line x1="395" y1="120" x2="395" y2="252" stroke="#FFFFFF" strokeWidth="4" opacity="0.35" strokeLinecap="round" />
                <line x1="374" y1="120" x2="372" y2="250" stroke="#FFFFFF" strokeWidth="3" opacity="0.25" strokeLinecap="round" />

                {/* Sparkling Carbonation Bubbles */}
                <circle cx="422" cy="232" r="2.2" fill="#FEF3C7" opacity="0.75" />
                <circle cx="412" cy="208" r="2.8" fill="#FFFFFF" opacity="0.85" />
                <circle cx="404" cy="228" r="1.8" fill="#FEF3C7" opacity="0.65" />
                <circle cx="386" cy="214" r="2.6" fill="#FFFFFF" opacity="0.8" />
                <circle cx="374" cy="226" r="2.2" fill="#FEF3C7" opacity="0.75" />
                <circle cx="416" cy="176" r="2.4" fill="#FFFFFF" opacity="0.9" />
                <circle cx="394" cy="186" r="1.8" fill="#FEF3C7" opacity="0.7" />
                <circle cx="382" cy="164" r="2.8" fill="#FFFFFF" opacity="0.95" />
              </g>
            </g>

            {/* Permanent Creamy Foam Collar */}
            <path
              d="M 356 112 C 356 122, 368 126, 382 124 C 396 122, 410 126, 424 123 C 432 121, 434 116, 434 112 Z"
              className={styles.foamCollar}
            />

            {/* Solid Crystalline Stein Glass Base */}
            <path
              d="M 433 252 L 357 252 L 359 268 C 360 274, 367 278, 378 278 L 412 278 C 423 278, 430 274, 431 268 Z"
              fill="rgba(255, 255, 255, 0.35)"
              className={styles.inkOutline}
            />
            {/* Cut flutes on base */}
            <line x1="415" y1="254" x2="417" y2="274" stroke="#13273A" strokeWidth="2.2" opacity="0.45" strokeLinecap="round" />
            <line x1="395" y1="254" x2="395" y2="274" stroke="#13273A" strokeWidth="2.5" opacity="0.55" strokeLinecap="round" />
            <line x1="375" y1="254" x2="373" y2="274" stroke="#13273A" strokeWidth="2.2" opacity="0.45" strokeLinecap="round" />

            {/* Stein Outer Body Glass Outline */}
            <path
              d="M 437 108 L 353 108 L 357 252 C 359 264, 367 270, 378 270 L 412 270 C 423 270, 431 264, 433 252 Z"
              className={styles.inkOutline}
              fill="none"
            />

            {/* Glass Surface Vertical Glints */}
            <path d="M 429 116 L 424 116 L 427 248 L 431 248 Z" className={styles.glassHighlight} />
            <path d="M 362 118 L 358 118 L 362 248 L 365 248 Z" className={styles.glassHighlight} opacity="0.5" />

            {/* Oval Glass Rim */}
            <ellipse cx="395" cy="108" rx="42" ry="5.5" stroke="#13273A" strokeWidth="2.6" fill="none" />

            {/* Pillowy Creamy Foam Head (Bọt kem nảy tung khi va chạm) */}
            <g className="beer-foam-right" style={{ transformOrigin: "395px 108px" }}>
              {/* Foam Multi-lobed Cap */}
              <path
                d="M 442 112 C 447 98, 432 90, 420 92 C 412 80, 394 78, 382 88 C 372 78, 354 82, 348 96 C 341 104, 346 118, 352 124 C 362 128, 376 124, 388 126 C 402 128, 418 124, 430 126 C 438 126, 444 120, 442 112 Z"
                className={styles.foamBody}
              />
              {/* Foam Contour Swirls */}
              <path d="M 426 100 C 420 94, 408 94, 402 100" stroke="#13273A" strokeWidth="2" strokeLinecap="round" fill="none" />
              <path d="M 392 96 C 384 90, 372 92, 366 100" stroke="#13273A" strokeWidth="2" strokeLinecap="round" fill="none" />
              <ellipse cx="410" cy="96" rx="6" ry="4" className={styles.foamHighlight} />
              <ellipse cx="382" cy="94" rx="7" ry="4.5" className={styles.foamHighlight} />
              <ellipse cx="362" cy="100" rx="5" ry="3.5" className={styles.foamHighlight} />

              {/* Seductive foam drip cascading on the outer rim */}
              <path
                d="M 354 110 C 350 112, 347 118, 347 125 C 347 132, 352 135, 356 130 C 358 126, 358 116, 354 110 Z"
                className={styles.foamBody}
              />
            </g>

            {/* =============================================================
                NATURAL CARTOON HAND (Firmly Grasping the Handle Bar)
                ============================================================= */}
            {/* Palm meat wrapped securely around the outer bar */}
            <path
              d="M 496 165 C 496 155, 486 150, 478 152 C 478 176, 480 198, 486 212 C 494 206, 498 190, 496 165 Z"
              className={styles.skinRight}
            />

            {/* Thumb resting comfortably on upper handle curve */}
            <path
              d="M 484 142 C 476 138, 462 140, 458 148 C 458 154, 466 158, 478 156 Z"
              className={styles.skinRight}
            />

            {/* 4 Chunky Fingers securely clasping the handle bar */}
            {/* Index Finger */}
            <path
              d="M 492 156 C 482 152, 468 154, 464 160 C 464 167, 476 170, 488 168 Z"
              className={styles.skinRight}
            />
            {/* Middle Finger */}
            <path
              d="M 494 170 C 482 166, 466 168, 462 174 C 462 181, 476 184, 490 182 Z"
              className={styles.skinRight}
            />
            {/* Ring Finger */}
            <path
              d="M 492 184 C 482 180, 468 182, 464 188 C 464 195, 476 198, 490 196 Z"
              className={styles.skinRight}
            />
            {/* Pinky Finger */}
            <path
              d="M 490 198 C 480 194, 470 196, 466 202 C 466 208, 478 211, 488 208 Z"
              className={styles.skinRight}
            />
          </g>
        </g>

        {/* =================================================================
            CONTACT SPARK & 16 BOUNDED DROPLETS
            ================================================================= */}
        <g className="beer-contact-group">
          {/* High-energy Comic Impact Spark Flash at Collision Center */}
          <g className={`beer-spark ${styles.spark}`} style={{ transformOrigin: "300px 108px" }} opacity="0">
            {/* Primary Sharp 4-ray Star Needle */}
            <polygon
              points="300,88 303,105 320,108 303,111 300,128 297,111 280,108 297,105"
              fill="#FFDE59"
              stroke="#13273A"
              strokeWidth="2"
              strokeLinejoin="round"
            />
            {/* Secondary Diagonal Diamond Rays */}
            <polygon
              points="300,98 304,104 312,96 306,106 312,120 304,112 300,118 296,112 288,120 294,106 288,96 296,104"
              fill="#FFFFFF"
              stroke="#13273A"
              strokeWidth="1.4"
            />
            {/* Bright Flash Core */}
            <circle cx="300" cy="108" r="5" fill="#FFFFFF" stroke="#13273A" strokeWidth="1.5" />
          </g>

          {/* Frothing Beer & Foam Droplets leaping upward from clink */}
          <g className="beer-droplets-wrap" transform="translate(300, 108)">
            <circle className={`beer-droplet beer-droplet-1 ${styles.droplet} ${styles.dropletAmber}`} cx="-6" cy="-4" r="4" opacity="0" />
            <circle className={`beer-droplet beer-droplet-2 ${styles.droplet} ${styles.dropletFoam}`} cx="6" cy="-6" r="4.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-3 ${styles.droplet} ${styles.dropletAmber}`} cx="-12" cy="-2" r="3.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-4 ${styles.droplet} ${styles.dropletAmber}`} cx="12" cy="-3" r="3.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-5 ${styles.droplet} ${styles.dropletFoam}`} cx="-4" cy="-14" r="5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-6 ${styles.droplet} ${styles.dropletAmber}`} cx="4" cy="-16" r="3" opacity="0" />
            <circle className={`beer-droplet beer-droplet-7 ${styles.droplet} ${styles.dropletAmber}`} cx="-20" cy="0" r="3" opacity="0" />
            <circle className={`beer-droplet beer-droplet-8 ${styles.droplet} ${styles.dropletFoam}`} cx="20" cy="-1" r="3" opacity="0" />
            <circle className={`beer-droplet beer-droplet-9 ${styles.droplet} ${styles.dropletAmber}`} cx="-15" cy="-8" r="4.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-10 ${styles.droplet} ${styles.dropletAmber}`} cx="15" cy="-8" r="4.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-11 ${styles.droplet} ${styles.dropletAmber}`} cx="-25" cy="-15" r="3" opacity="0" />
            <circle className={`beer-droplet beer-droplet-12 ${styles.droplet} ${styles.dropletAmber}`} cx="25" cy="-15" r="3" opacity="0" />
            <circle className={`beer-droplet beer-droplet-13 ${styles.droplet} ${styles.dropletFoam}`} cx="0" cy="-22" r="5.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-14 ${styles.droplet} ${styles.dropletFoam}`} cx="-10" cy="-25" r="4" opacity="0" />
            <circle className={`beer-droplet beer-droplet-15 ${styles.droplet} ${styles.dropletAmber}`} cx="-8" cy="-20" r="2.5" opacity="0" />
            <circle className={`beer-droplet beer-droplet-16 ${styles.droplet} ${styles.dropletFoam}`} cx="10" cy="-25" r="4" opacity="0" />
          </g>
        </g>
      </svg>
    </div>
  );
}
