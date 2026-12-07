/**
 * A damped harmonic spring, specified the way Apple specifies them:
 *   response  seconds for one undamped oscillation (lower = quicker)
 *   damping   damping fraction (1 = critically damped, < 1 = overshoot)
 *
 * Interruptible by construction: setting a new target mid-flight keeps the current
 * position and velocity, so motion redirects instead of restarting.
 */

export interface SpringOptions {
  response?: number;
  damping?: number;
  /** Settle once position and velocity are within this distance of rest. */
  precision?: number;
}

const reduceMotion = () =>
  typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

const STEP = 1 / 240;

export class Spring {
  current = $state(0);
  #target = 0;
  #velocity = 0;
  #k: number;
  #c: number;
  #precision: number;
  #frame = 0;
  #last = 0;

  constructor(value: number, { response = 0.3, damping = 0.86, precision = 0.01 }: SpringOptions = {}) {
    this.current = value;
    this.#target = value;
    const omega = (2 * Math.PI) / response;
    this.#k = omega * omega;
    this.#c = 2 * damping * omega;
    this.#precision = precision;
  }

  get target(): number {
    return this.#target;
  }

  set(target: number, { instant = false } = {}): void {
    this.#target = target;
    if (instant || reduceMotion() || !Number.isFinite(this.current)) {
      this.#stop();
      this.current = target;
      this.#velocity = 0;
      return;
    }
    if (!this.#frame) {
      this.#last = performance.now();
      this.#frame = requestAnimationFrame(this.#tick);
    }
  }

  #tick = (now: number): void => {
    // Clamp long gaps (background tab) so the spring never explodes.
    let dt = Math.min((now - this.#last) / 1000, 1 / 20);
    this.#last = now;
    let x = this.current;
    let v = this.#velocity;
    while (dt > 0) {
      const h = Math.min(STEP, dt);
      v += (-this.#k * (x - this.#target) - this.#c * v) * h;
      x += v * h;
      dt -= h;
    }
    if (Math.abs(x - this.#target) < this.#precision && Math.abs(v) < this.#precision * 10) {
      this.current = this.#target;
      this.#velocity = 0;
      this.#frame = 0;
      return;
    }
    this.current = x;
    this.#velocity = v;
    this.#frame = requestAnimationFrame(this.#tick);
  };

  #stop(): void {
    if (this.#frame) cancelAnimationFrame(this.#frame);
    this.#frame = 0;
  }
}
