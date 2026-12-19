type Lane = 0 | 1;
type Booking = { id: string; name: string; lane: Lane; start: number; end: number; due: number };

type Scenario = {
  label: string;
  description: string;
  resources: readonly [string, string];
  chartLabels: readonly [string, string];
  outageUntil: number;
  bookings: Booking[];
};

export const demoWindow = { opens: 540, closes: 720 };

export const scenarios = {
  bakery: {
    label: "Bakery",
    description: "An oven breaks before a cupcake batch is due for pickup.",
    resources: ["Oven 1", "Oven 2"],
    chartLabels: ["Oven 1", "Oven 2"],
    outageUntil: 650,
    bookings: [
      { id: "cupcakes", name: "Cupcake batch", lane: 0, start: 550, end: 590, due: 635 },
      { id: "cookies", name: "Cookies", lane: 1, start: 540, end: 585, due: 610 },
      { id: "cake", name: "Celebration cake", lane: 0, start: 660, end: 705, due: 720 },
    ],
  },
  kirana: {
    label: "Kirana Store",
    description: "A packing station goes offline during the morning order rush.",
    resources: ["Packing station 1", "Packing station 2"],
    chartLabels: ["Packing 1", "Packing 2"],
    outageUntil: 605,
    bookings: [
      { id: "order-a", name: "Grocery order A", lane: 0, start: 550, end: 570, due: 590 },
      { id: "order-b", name: "Grocery order B", lane: 0, start: 575, end: 595, due: 620 },
      { id: "bulk", name: "Bulk order", lane: 1, start: 555, end: 575, due: 610 },
      { id: "restock", name: "Restock task", lane: 0, start: 645, end: 670, due: 700 },
    ],
  },
  clinic: {
    label: "Winter Clinic",
    description: "A winter health camp opens at 10:00. Room 1 needs a heater repair until 10:15. Move the equipment setup to a free room so camp preparation finishes before opening. Administrative tasks only.",
    resources: ["Operations room 1", "Operations room 2"],
    chartLabels: ["Room 1", "Room 2"],
    outageUntil: 615,
    bookings: [
      { id: "setup", name: "Equipment setup", lane: 0, start: 555, end: 585, due: 600 },
      { id: "supplies", name: "Supply check", lane: 1, start: 540, end: 565, due: 595 },
      { id: "prepare", name: "Room preparation", lane: 0, start: 630, end: 655, due: 690 },
    ],
  },
} satisfies Record<string, Scenario>;

export type ScenarioKey = keyof typeof scenarios;
export type { Booking };

function nextSlot(booking: Booking, lane: Lane, scenario: Scenario, reserved: Booking[]) {
  const duration = booking.end - booking.start;
  let start = Math.max(booking.start, lane === 0 ? scenario.outageUntil : demoWindow.opens);
  const occupied = reserved.filter(item => item.lane === lane).sort((a, b) => a.start - b.start);
  for (const item of occupied) {
    if (start + duration <= item.start) break;
    start = Math.max(start, item.end);
  }
  return { ...booking, lane, start, end: start + duration };
}

export function simulateRecovery(scenario: Scenario) {
  const affected = scenario.bookings.filter(booking => booking.lane === 0 && booking.start < scenario.outageUntil)
    .sort((a, b) => a.due - b.due);
  const bookings: Booking[] = scenario.bookings.filter(booking => !affected.includes(booking));
  const moves = affected.map(booking => {
    const wait = nextSlot(booking, 0, scenario, bookings);
    const switchResource = nextSlot(booking, 1, scenario, bookings);
    const proposed = switchResource.end < wait.end ? switchResource : wait;
    bookings.push(proposed);
    return { booking, wait, switchResource, proposed };
  });
  return {
    affected, bookings, moves,
    late: bookings.filter(booking => booking.end > booking.due).length,
    minutesLate: bookings.reduce((sum, booking) => sum + Math.max(booking.end - booking.due, 0), 0),
  };
}
