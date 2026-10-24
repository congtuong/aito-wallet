import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import type React from "react";
import { E } from "@/lib/motion/tokens";

export interface LandingAnimationRefs {
  containerRef: React.RefObject<HTMLDivElement | null>;
  hero3DRef: React.RefObject<HTMLDivElement | null>;
  scrollLineRef: React.RefObject<HTMLDivElement | null>;
  mockupSectionRef: React.RefObject<HTMLDivElement | null>;
  mockupRef: React.RefObject<HTMLDivElement | null>;
  floatLeftRef: React.RefObject<HTMLDivElement | null>;
  floatRightRef: React.RefObject<HTMLDivElement | null>;
  bentoSectionRef: React.RefObject<HTMLDivElement | null>;
  bentoRef: React.RefObject<HTMLDivElement | null>;
  bentoOrbsRef: React.RefObject<HTMLDivElement | null>;
  horizontalSectionRef: React.RefObject<HTMLDivElement | null>;
  horizontalWrapperRef: React.RefObject<HTMLDivElement | null>;
  aiSectionRef: React.RefObject<HTMLDivElement | null>;
}

/** Mouse parallax for the 3D hero. */
export function createHeroParallaxHandler(
  hero3DRef: React.RefObject<HTMLDivElement | null>,
) {
  return (e: MouseEvent) => {
    if (!hero3DRef.current) return;
    const { clientX, clientY } = e;
    const xPos = (clientX / window.innerWidth - 0.5) * 20; // -10 to 10
    const yPos = (clientY / window.innerHeight - 0.5) * 20;

    gsap.to(hero3DRef.current, {
      rotateY: xPos,
      rotateX: -yPos,
      ease: E.quart,
      duration: 1,
    });
  };
}

/** 1. Bento Orbs Animation */
function animateBentoOrbs(
  bentoOrbsRef: React.RefObject<HTMLDivElement | null>,
) {
  const bOrbs = bentoOrbsRef.current?.children;
  if (bOrbs) {
    Array.from(bOrbs).forEach((orb, i) => {
      gsap.to(orb, {
        x: "random(-300, 300)",
        y: "random(-300, 300)",
        scale: "random(0.8, 1.5)",
        rotation: "random(-45, 45)",
        duration: "random(20, 30)",
        ease: "sine.inOut",
        repeat: -1,
        yoyo: true,
        delay: i * -5,
      });
    });
  }
}

/** 2. Hyper-speed 3D Fly-In & Continuous Tumble for all 10 items */
function animateFloatingItems() {
  for (let i = 1; i <= 10; i++) {
    const item = `.floating-item-${i}`;
    gsap.fromTo(
      item,
      {
        z: 1500,
        opacity: 0,
        scale: 0.2,
        rotateX: "random(-90, 90)",
        rotateY: "random(-90, 90)",
      },
      {
        z: 0,
        opacity: 1,
        scale: 1,
        rotateX: 0,
        rotateY: 0,
        duration: 2.5,
        ease: "expo.out",
        delay: i * 0.08,
      },
    );

    gsap.to(item, {
      y: "random(-60, 60)",
      x: "random(-40, 40)",
      z: "random(-100, 100)",
      rotationX: "random(-30, 30)",
      rotationY: "random(-30, 30)",
      rotationZ: "random(-15, 15)",
      duration: "random(5, 10)",
      ease: "sine.inOut",
      repeat: -1,
      yoyo: true,
      delay: 2.5 + i * 0.1,
    });
  }
}

/** 3. Hero Reveal (Elegant 3D Flip) */
function animateHeroReveal() {
  const tl = gsap.timeline();
  tl.fromTo(
    ".hero-badge",
    { opacity: 0, y: 30, rotateX: 90, transformOrigin: "bottom center" },
    { opacity: 1, y: 0, rotateX: 0, duration: 1.2, ease: "expo.out" },
  )
    .fromTo(
      ".hero-title-line",
      {
        opacity: 0,
        y: 80,
        rotateX: -90,
        transformOrigin: "top center",
        filter: "blur(20px)",
      },
      {
        opacity: 1,
        y: 0,
        rotateX: 0,
        filter: "blur(0px)",
        duration: 1.5,
        stagger: 0.2,
        ease: "expo.out",
      },
      "-=1",
    )
    .fromTo(
      ".hero-desc",
      { opacity: 0, y: 30, rotateX: 45, filter: "blur(10px)" },
      {
        opacity: 1,
        y: 0,
        rotateX: 0,
        filter: "blur(0px)",
        duration: 1.2,
        ease: E.expo,
      },
      "-=1.2",
    )
    .fromTo(
      ".hero-cta",
      { opacity: 0, y: 40, scale: 0.8, rotateX: 30 },
      {
        opacity: 1,
        y: 0,
        scale: 1,
        rotateX: 0,
        duration: 1.2,
        stagger: 0.1,
        ease: "back.out(1.7)",
      },
      "-=1",
    )
    .fromTo(
      ".hero-scroll",
      { opacity: 0 },
      { opacity: 1, duration: 2, ease: E.quint },
      "-=0.5",
    );
}

/** Scroll Flow Indicator Line */
function animateScrollFlowLine(
  scrollLineRef: React.RefObject<HTMLDivElement | null>,
  containerRef: React.RefObject<HTMLDivElement | null>,
) {
  gsap.to(scrollLineRef.current, {
    height: "100%",
    ease: "none",
    scrollTrigger: {
      trigger: containerRef.current,
      start: "top top",
      end: "bottom bottom",
      scrub: 0,
    },
  });
}

/** 4. Mockup Showcase — pin the section and reveal the mockups. */
function animateMockupShowcase(refs: LandingAnimationRefs, isMobile: boolean) {
  const { mockupSectionRef, mockupRef, floatLeftRef, floatRightRef } = refs;
  if (mockupSectionRef.current) {
    ScrollTrigger.create({
      trigger: mockupSectionRef.current,
      start: "top top",
      end: "+=150%",
      pin: true,
      pinSpacing: true,
      anticipatePin: 1,
    });
  }

  if (!isMobile) {
    gsap.fromTo(
      mockupRef.current,
      {
        rotateX: 45,
        scale: 0.8,
        y: 200,
        opacity: 0,
        boxShadow: "0 0 0px rgba(0,0,0,0)",
      },
      {
        rotateX: 0,
        scale: 1,
        y: -20,
        opacity: 1,
        boxShadow:
          "0 40px 100px -20px rgba(0,0,0,0.15), 0 20px 40px -20px rgba(0,0,0,0.1)",
        ease: E.quart,
        scrollTrigger: {
          trigger: mockupSectionRef.current,
          start: "top 80%",
          end: "+=150%",
          scrub: 1.2,
        },
      },
    );
  }

  if (!isMobile) {
    gsap.fromTo(
      floatLeftRef.current,
      { y: 200, x: -80, opacity: 0, rotateZ: -15, scale: 0.8 },
      {
        y: -100,
        x: 0,
        opacity: 1,
        rotateZ: -5,
        scale: 1,
        ease: "none",
        scrollTrigger: {
          trigger: mockupSectionRef.current,
          start: "top 80%",
          end: "+=150%",
          scrub: 1.5,
          pinnedContainer: mockupSectionRef.current,
        },
      },
    );
  }

  gsap.fromTo(
    floatRightRef.current,
    {
      y: isMobile ? 100 : 300,
      x: isMobile ? 0 : 80,
      opacity: 0,
      rotateZ: isMobile ? 0 : 15,
      scale: 0.8,
    },
    {
      y: isMobile ? 0 : -50,
      x: 0,
      opacity: 1,
      rotateZ: isMobile ? 0 : 6,
      scale: 1,
      ease: "none",
      scrollTrigger: {
        trigger: mockupSectionRef.current,
        start: isMobile ? "top 90%" : "top 80%",
        end: "+=150%",
        scrub: isMobile ? 0.5 : 1,
        pinnedContainer: mockupSectionRef.current,
      },
    },
  );
}

/** Continuous floating/bobbing (Applied to children to avoid conflict with ScrollTrigger on parents) */
function animateMockupBobbing(
  floatLeftRef: React.RefObject<HTMLDivElement | null>,
  floatRightRef: React.RefObject<HTMLDivElement | null>,
) {
  if (floatLeftRef.current?.children[0]) {
    gsap.to(floatLeftRef.current.children[0], {
      y: "+=15",
      duration: 3,
      ease: "sine.inOut",
      repeat: -1,
      yoyo: true,
    });
  }
  if (floatRightRef.current?.children[0]) {
    gsap.to(floatRightRef.current.children[0], {
      y: "-=15",
      duration: 4,
      ease: "sine.inOut",
      repeat: -1,
      yoyo: true,
    });
  }
}

/** 5. Bento Grid Crazy Scrub Animation */
function animateBentoGrid(refs: LandingAnimationRefs) {
  const { bentoSectionRef, bentoRef } = refs;
  if (bentoSectionRef.current) {
    ScrollTrigger.create({
      trigger: bentoSectionRef.current,
      start: "top top",
      end: "+=200%",
      pin: true,
      pinSpacing: true,
      anticipatePin: 1,
    });
  }

  gsap.fromTo(
    ".bento-header",
    { opacity: 0, y: 80, scale: 0.9, rotateX: 20 },
    {
      opacity: 1,
      y: 0,
      scale: 1,
      rotateX: 0,
      ease: E.quart,
      scrollTrigger: {
        trigger: bentoSectionRef.current,
        start: "top 60%",
        end: "+=80%",
        scrub: 1.2,
      },
    },
  );

  const bentoItems = bentoRef.current?.children;
  if (bentoItems) {
    // Find the actual grid items, skipping the orb background div
    const gridItems = Array.from(bentoItems).filter(
      (item) => !item.classList.contains("pointer-events-none"),
    );

    gridItems.forEach((item, index) => {
      const isEven = index % 2 === 0;
      gsap.fromTo(
        item,
        {
          opacity: 0,
          y: 100,
          scale: 0.8,
          rotateX: -60,
          rotateY: isEven ? 15 : -15,
          transformOrigin: "center top",
          filter: "blur(20px)",
        },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          rotateX: 0,
          rotateY: 0,
          rotateZ: 0,
          filter: "blur(0px)",
          ease: "expo.out",
          scrollTrigger: {
            trigger: bentoSectionRef.current,
            start: "top 60%",
            end: `+=${120 + index * 10}%`,
            scrub: 1.5,
          },
        },
      );
    });
  }
}

/** 6. Horizontal Scroll Section */
function animateHorizontalScroll(refs: LandingAnimationRefs) {
  const hSection = refs.horizontalSectionRef.current;
  const hWrapper = refs.horizontalWrapperRef.current;

  if (hSection && hWrapper) {
    const scrollDistance = window.innerWidth < 768 ? 250 : 150;

    gsap.to(hWrapper, {
      x: () => `-${scrollDistance}vw`,
      ease: "none",
      scrollTrigger: {
        trigger: hSection,
        start: "top top",
        end: () => `+=${scrollDistance + 80}%`,
        pin: true,
        pinSpacing: true,
        scrub: 1,
        invalidateOnRefresh: true,
        anticipatePin: 1,
      },
    });
  }
}

/** 7. AI Section Reveal & 3D Effect */
function animateAiSection(aiSectionRef: React.RefObject<HTMLDivElement | null>) {
  if (aiSectionRef.current) {
    ScrollTrigger.create({
      trigger: aiSectionRef.current,
      start: "top top",
      end: "+=150%",
      pin: true,
      pinSpacing: true,
      anticipatePin: 1,
    });

    // Elegant reveal for AI Section content
    const aiHeader = aiSectionRef.current.querySelector(".ai-header");
    if (aiHeader) {
      gsap.fromTo(
        aiHeader,
        { opacity: 0, y: 100, rotateX: 30 },
        {
          opacity: 1,
          y: 0,
          rotateX: 0,
          scrollTrigger: {
            trigger: aiSectionRef.current,
            start: "top 90%",
            end: "top 40%",
            scrub: 1.2,
          },
        },
      );
    }

    gsap.fromTo(
      ".ai-receipt",
      { rotateX: 45, y: 150, opacity: 0, scale: 0.8 },
      {
        rotateX: 10,
        y: 0,
        opacity: 1,
        scale: 1,
        scrollTrigger: {
          trigger: aiSectionRef.current,
          start: "top 80%",
          end: "top 10%",
          scrub: 1.5,
        },
      },
    );
  }
}

/** 8. Hide Navbar on Scroll */
function animateNavbarHide() {
  ScrollTrigger.create({
    start: "top top",
    onUpdate: (self) => {
      if (self.direction === 1) {
        // Scrolling down
        gsap.to("header", {
          y: -100,
          xPercent: -50,
          opacity: 0,
          duration: 0.4,
          ease: E.quint,
        });
      } else {
        // Scrolling up
        gsap.to("header", {
          y: 0,
          xPercent: -50,
          opacity: 1,
          duration: 0.4,
          ease: E.quint,
        });
      }
    },
  });
}

/**
 * Runs every landing-page scroll animation. Must be called from inside the
 * page's `gsap.context(...)` callback so the context keeps ownership of the
 * tweens and scroll triggers it creates.
 */
export function runLandingAnimations(refs: LandingAnimationRefs) {
  animateBentoOrbs(refs.bentoOrbsRef);
  animateFloatingItems();
  animateHeroReveal();
  animateScrollFlowLine(refs.scrollLineRef, refs.containerRef);

  const isMobile = typeof window !== "undefined" && window.innerWidth < 768;

  animateMockupShowcase(refs, isMobile);
  animateMockupBobbing(refs.floatLeftRef, refs.floatRightRef);
  animateBentoGrid(refs);
  animateHorizontalScroll(refs);
  animateAiSection(refs.aiSectionRef);
  animateNavbarHide();
}
