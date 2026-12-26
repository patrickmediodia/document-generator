/*
 * The question before a form's answers are lost, on every way to close it, and
 * the history that it leaves.
 */
import { expect } from "@playwright/test";
import type { Page } from "@playwright/test";

import { chooseFile } from "../helpers/files";
import { expectForm, openForm } from "../helpers/form-template";
import {
  addDocument,
  addTemplates,
  storedUpload,
  test,
} from "../helpers/library";
import { causesErrors, errorStatus } from "../helpers/page-errors";
import { formDocument } from "../helpers/word-file";

function question(page: Page) {
  return page.getByRole("dialog", { name: "Close without saving?" });
}

function client(page: Page) {
  return page.getByRole("textbox", { name: "Client" });
}

function button(page: Page, name: string) {
  return page.getByRole("button", { name, exact: true });
}

function card(page: Page, name: string) {
  return page.getByRole("link", { name, exact: true });
}

async function entries(page: Page) {
  return page.evaluate(() => window.history.length);
}

async function expectGallery(page: Page) {
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByRole("heading", { name: "Templates" })).toBeVisible();
  expect(new URL(page.url()).hash).toMatch(/^(?:#\/)?$/u);
  // The page behind scrolls again.
  await expect
    .poll(() =>
      page.evaluate(() => getComputedStyle(document.documentElement).overflowY),
    )
    .toBe("visible");
}

/**
 * Opens a form from its card. Before it is the gallery, and before that another
 * page. With `isDeeper`, a second entry of the gallery lies between.
 */
async function openFromCard(page: Page, isDeeper = false) {
  await addDocument(
    page.request,
    "Offer",
    formDocument({ text: ["Client", "Total"], date: ["Start date"] }),
  );
  await page.goto("about:blank");
  await page.goto("/");
  if (isDeeper) {
    await page.evaluate(() => {
      window.location.hash = "#/templates";
    });
  }
  await card(page, "Offer").click();
  await expectForm(page, "Offer");
}

/** Types an answer, and gives the address and the number of entries. */
async function type(page: Page) {
  await client(page).fill("Ada Lovelace");
  return { address: page.url(), count: await entries(page) };
}

/** The form is as it was left: its text, its field, its address and history. */
async function expectKept(
  page: Page,
  { address, count }: { address: string; count: number },
) {
  await expect(question(page)).toBeHidden();
  await expect(client(page)).toBeFocused();
  await expect(client(page)).toHaveValue("Ada Lovelace");
  await expect(page).toHaveURL(address);
  expect(await entries(page)).toBe(count);
}

/** Loads the present address once more, for which Firefox renews the entry. */
async function loadAgain(page: Page) {
  await page.evaluate(() => {
    window.location.assign(window.location.href);
  });
}

/** Changes the address, more than once without waiting in between. */
async function visit(page: Page, ...addresses: string[]) {
  await page.evaluate((hashes) => {
    for (const hash of hashes) {
      window.location.hash = hash;
    }
  }, addresses);
}

/** Opens the gallery with another page before it, and gives a form's address. */
async function openGallery(page: Page, ...names: string[]) {
  for (const name of names) {
    const fields = formDocument({ text: ["Client", name] });
    await addDocument(page.request, name, fields);
  }
  await page.goto("about:blank");
  await page.goto("/#/");
  return Promise.all(
    names.map(
      async (name) => (await card(page, name).getAttribute("href")) ?? "",
    ),
  );
}

/** Close still asks, so the app has not lost its place in the history. */
async function expectCloseAsks(page: Page) {
  await button(page, "Close").click();
  await expect(question(page)).toBeVisible();
}

const ways = [
  { way: "Close", close: (page: Page) => button(page, "Close").click() },
  { way: "Escape", close: (page: Page) => page.keyboard.press("Escape") },
  { way: "a click beside", close: (page: Page) => page.mouse.click(20, 300) },
  {
    way: "two clicks on Close",
    close: (page: Page) => button(page, "Close").dblclick({ delay: 20 }),
  },
  {
    way: "two clicks beside",
    close: (page: Page) => page.mouse.dblclick(20, 300, { delay: 20 }),
  },
  {
    way: "two clicks beside, the second on the question",
    close: (page: Page) => page.mouse.dblclick(400, 360, { delay: 20 }),
  },
  {
    way: "Back",
    close: async (page: Page) => {
      await page.goBack();
    },
  },
  {
    way: "Back twice",
    isDeeper: true,
    close: async (page: Page) => {
      await page.goBack();
      await page.goBack();
    },
  },
  {
    way: "two steps back at once",
    isDeeper: true,
    close: (page: Page) =>
      page.evaluate(() => {
        window.history.back();
        window.history.back();
      }),
  },
];

for (const { way, close, isDeeper } of ways) {
  test(`asks on ${way}, and keeps the form`, async ({ page }) => {
    await openFromCard(page, isDeeper);
    const before = await type(page);

    await close(page);

    await expect(button(page, "Keep editing")).toBeFocused();
    await button(page, "Keep editing").click();
    await expectKept(page, before);
  });

  test(`opens empty after ${way} and discard`, async ({ page }) => {
    await openFromCard(page, isDeeper);
    await type(page);

    await close(page);
    await button(page, "Discard answers").click();

    await expectGallery(page);
    await card(page, "Offer").click();
    await expect(client(page)).toHaveValue("");
  });
}

for (const { way, close } of ways.filter(({ isDeeper }) => isDeeper !== true)) {
  test(`closes at once on ${way} without answers`, async ({ page }) => {
    await openFromCard(page);

    await close(page);

    await expectGallery(page);
  });
}

test("keeps to the app after the same address was loaded again", async ({
  page,
}) => {
  await openGallery(page, "Offer");
  await loadAgain(page);
  await card(page, "Offer").click();
  await expectForm(page, "Offer");
  const before = await type(page);

  await page.goBack();
  await button(page, "Keep editing").click();

  await expectKept(page, before);
  await expectCloseAsks(page);
});

test("finds the form again after a form was loaded again", async ({ page }) => {
  const [, invoice = ""] = await openGallery(page, "Offer", "Invoice");
  await card(page, "Offer").click();
  await expectForm(page, "Offer");
  await loadAgain(page);
  await visit(page, invoice);
  await expectForm(page, "Invoice");
  await page.goBack();
  await expectForm(page, "Offer");
  const before = await type(page);

  await page.goForward();
  await button(page, "Keep editing").click();

  await expectKept(page, before);
  await expectCloseAsks(page);
});

test("finds the form again after two quick address changes", async ({
  page,
}) => {
  const [offer = ""] = await openGallery(page, "Offer");
  await visit(page, "#/templates", offer);
  await expectForm(page, "Offer");
  const before = await type(page);

  await page.goBack();
  await button(page, "Keep editing").click();

  await expectKept(page, before);
  // The entry before the form is still the one it was.
  await page.goBack();
  await expect(question(page)).toBeVisible();
  await expect(page).toHaveURL(/#\/templates$/u);
});

test("tells two addresses of the gallery apart", async ({ page }) => {
  await addDocument(page.request, "Offer", formDocument({ text: ["Client"] }));
  await page.goto("about:blank");
  await page.goto("/");
  await visit(page, "#/templates");
  await page.goBack();
  // "/#" takes the place of the later entry, so the history grows no longer.
  await page.evaluate(() => {
    window.location.assign("/#");
  });
  await card(page, "Offer").click();
  await expectForm(page, "Offer");
  const before = await type(page);

  await page.evaluate(() => {
    window.history.go(-2);
  });
  await button(page, "Keep editing").click();

  await expectKept(page, before);
  // The entry before the form is still the one it was.
  await page.goBack();
  await expect(question(page)).toBeVisible();
  expect(await page.evaluate(() => window.location.href)).toMatch(/\/#$/u);
});

test("stays when the browser is told to, on a step out of the app", async ({
  page,
}) => {
  await openFromCard(page);
  const before = await type(page);
  let asked = "";
  page.on("dialog", (dialog) => {
    asked = dialog.type();
    void dialog.dismiss();
  });

  await page.evaluate(() => {
    window.history.go(-2);
  });

  await expect.poll(() => asked).toBe("beforeunload");
  await expectKept(page, before);
});

test("discards nothing on a double click where the button comes up", async ({
  page,
}) => {
  // Wide enough for the question's buttons to lie beside the drawer.
  await page.setViewportSize({ width: 1920, height: 720 });
  await openFromCard(page);
  const before = await type(page);
  await button(page, "Close").click();
  const box = await button(page, "Discard answers").boundingBox();
  await page.keyboard.press("Escape");
  await expectKept(page, before);

  await page.mouse.dblclick((box?.x ?? 0) + 5, (box?.y ?? 0) + 5, {
    delay: 300,
  });

  await expect(question(page)).toBeVisible();
  // Under the question, the form is hidden from screen readers.
  await expect(
    page.getByRole("textbox", { name: "Client", includeHidden: true }),
  ).toHaveValue("Ada Lovelace");
});

test("keeps the answers when Enter follows at once on Close", async ({
  page,
}) => {
  await openFromCard(page);
  const before = await type(page);
  await button(page, "Close").focus();

  await page.keyboard.press("Enter");
  await page.keyboard.press("Enter");

  await expectKept(page, before);
});

test("presses nothing in the question while Enter is held", async ({
  page,
}) => {
  await openFromCard(page);
  await type(page);
  await button(page, "Close").focus();

  await page.keyboard.down("Enter");
  // A key that is down already repeats.
  await page.keyboard.down("Enter");
  await page.keyboard.up("Enter");

  await expect(question(page)).toBeVisible();
  await expect(button(page, "Keep editing")).toBeFocused();
});

test("takes a second Escape as keep editing", async ({ page }) => {
  await openFromCard(page);
  const before = await type(page);

  await page.keyboard.press("Escape");
  await expect(button(page, "Keep editing")).toBeFocused();
  await page.keyboard.press("Escape");

  await expectKept(page, before);
});

test("asks again, however often the form is kept", async ({ page }) => {
  await openFromCard(page);
  const before = await type(page);

  for (const press of ["Escape", "Enter"]) {
    await page.goBack();
    await expect(button(page, "Keep editing")).toBeFocused();
    await page.keyboard.press(press);
    await expectKept(page, before);
  }
});

test("lets the question go on Forward to the form", async ({ page }) => {
  await openFromCard(page);
  const before = await type(page);

  await page.goBack();
  await expect(question(page)).toBeVisible();
  await page.goForward();

  await expect(question(page)).toBeHidden();
  await expect(client(page)).toHaveValue("Ada Lovelace");
  await expect(page).toHaveURL(before.address);
});

test("opens empty on Forward after a discard", async ({ page }) => {
  await openFromCard(page);
  await type(page);
  await button(page, "Close").click();
  await button(page, "Discard answers").click();
  await expectGallery(page);

  await page.goForward();

  await expectForm(page, "Offer");
  await expect(client(page)).toHaveValue("");
});

/** Adds a second template, and gives the address of its form. */
async function addInvoice(page: Page) {
  const id = await addDocument(
    page.request,
    "Invoice",
    formDocument({ text: ["Payer"] }),
  );
  return `#/templates/${id}`;
}

/** As someone does who changes the address by hand. */
async function typeAddress(page: Page, hash: string) {
  await page.evaluate((next) => {
    window.location.hash = next;
  }, hash);
}

test("asks on another template’s address", async ({ page }) => {
  await openFromCard(page);
  const other = await addInvoice(page);
  const before = await type(page);

  await typeAddress(page, other);
  await button(page, "Keep editing").click();
  await expect(client(page)).toBeFocused();
  await expect(page).toHaveURL(before.address);

  await typeAddress(page, other);
  await button(page, "Discard answers").click();
  await expectForm(page, "Invoice");
});

test("writes the address back when there is no way forward", async ({
  page,
}) => {
  await openFromCard(page);
  const other = await addInvoice(page);
  const before = await type(page);

  await page.goBack();
  await expect(question(page)).toBeVisible();
  await typeAddress(page, other);
  await button(page, "Keep editing").click();

  await expect(client(page)).toHaveValue("Ada Lovelace");
  await expect(page).toHaveURL(before.address);
  // Closing then goes back to the gallery.
  await button(page, "Close").click();
  await button(page, "Discard answers").click();
  await expectGallery(page);
});

test("asks about a date typed in part", async ({ page }) => {
  await openFromCard(page);
  await page.getByLabel("Start date").focus();
  await page.keyboard.type("12");

  await page.keyboard.press("Escape");

  await expect(button(page, "Keep editing")).toBeFocused();
});

test("asks about a first digit of a date before its key is up", async ({
  page,
  browserName,
}) => {
  // eslint-disable-next-line playwright/no-skipped-test -- Only one engine.
  test.skip(browserName !== "chromium", "The others report no such part.");
  await openFromCard(page);
  await page.getByLabel("Start date").focus();

  await page.keyboard.down("1");
  await page.keyboard.press("Escape");
  await page.keyboard.up("1");

  await expect(button(page, "Keep editing")).toBeFocused();
});

test("closes a dialog of the form for the question", async ({ page }) => {
  await openFromCard(page);
  const before = await type(page);
  await button(page, "Download Word file").click();
  await expect(button(page, "Download")).toBeVisible();

  await page.goBack();
  await button(page, "Keep editing").click();

  await expectKept(page, before);
  await expect(page.getByRole("dialog")).toHaveCount(1);
});

test("asks during a download, which discard cancels", async ({ page }) => {
  await openFromCard(page);
  await page.route("/api/templates/*/documents", () => undefined);
  await type(page);
  await button(page, "Download Word file").click();
  await button(page, "Download").click();
  await expect(button(page, "Preparing…")).toBeVisible();

  const gaveUp = page.waitForEvent("requestfailed");
  await button(page, "Close").click();
  await button(page, "Discard answers").click();

  await gaveUp;
  await expectGallery(page);
});

test("closes freely after a download", async ({ page }) => {
  await openFromCard(page);
  await type(page);
  await button(page, "Download Word file").click();
  const saved = page.waitForEvent("download");
  await button(page, "Download").click();
  await saved;
  await expect(page.getByText("Offer.docx downloaded.")).toBeVisible();

  await button(page, "Close").click();

  await expectGallery(page);
});

test("is left only when the browser asks, and reloads empty", async ({
  page,
}) => {
  await openFromCard(page);
  await type(page);
  let asked = "";
  page.on("dialog", (dialog) => {
    asked = dialog.type();
    void dialog.accept();
  });

  await page.reload();

  await expectForm(page, "Offer");
  await expect(client(page)).toHaveValue("");
  expect(asked).toBe("beforeunload");
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));
  // eslint-disable-next-line playwright/no-skipped-test -- Only one engine.
  test.skip(
    ({ browserName }) => browserName === "firefox",
    "Firefox does not log an answer with an error status.",
  );

  test("leaves out the download for a deleted template", async ({ page }) => {
    await openForm(page, page.request, { text: ["Client"] });
    const id = new URL(page.url()).hash.split("/").at(-1) ?? "";
    await type(page);
    await page.request.delete(`/api/templates/${id}`);
    await button(page, "Download Word file").click();
    await expect(
      page.getByText("This template is in the recycle bin."),
    ).toBeVisible();

    await button(page, "Close").click();

    await expect(question(page)).toContainText(
      'Your answers in "Offer" will be lost.',
    );
    await expect(question(page)).not.toContainText("Download");
    await button(page, "Discard answers").click();
    await expectGallery(page);
  });

  test("keeps the answers when a late check finds it deleted", async ({
    page,
  }) => {
    await addTemplates(page.request, "Invoice");
    await page.goto("/");
    await chooseFile(page, storedUpload("Invoice", "Invoice copy.docx"));
    await expect(button(page, "Show template")).toBeVisible();
    // The check is answered only once the form holds an answer.
    let answer: () => void = () => undefined;
    const held = new Promise<void>((resolve) => {
      answer = resolve;
    });
    let isCheck = true;
    await page.route("/api/templates/*", async (route) => {
      if (!isCheck) {
        await route.continue();
        return;
      }
      isCheck = false;
      await held;
      await route.fulfill({
        status: 404,
        json: { code: "template_not_found", message: "Gone." },
      });
    });
    await button(page, "Show template").click();
    await card(page, "Invoice").click();
    await expectForm(page, "Invoice");
    await client(page).fill("Ada Lovelace");

    const checked = page.waitForResponse(
      (response) => response.status() === 404,
    );
    answer();
    await checked;

    await expect(client(page)).toHaveValue("Ada Lovelace");
    await expect(client(page)).toBeFocused();
  });
});

test("has focus on the download button after blank fields by mouse", async ({
  page,
}) => {
  await openFromCard(page);
  await button(page, "Download Word file").click();
  const saved = page.waitForEvent("download");
  await button(page, "Download").click();
  await saved;

  await expect(button(page, "Download Word file")).toBeFocused();
  await page.keyboard.press("Escape");
  await expectGallery(page);
});

test('has focus on "Clear answers" after "Cancel" by mouse', async ({
  page,
}) => {
  await openFromCard(page);
  await client(page).fill("Ada");
  await button(page, "Clear answers").click();
  await button(page, "Cancel").click();

  await expect(button(page, "Clear answers")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(button(page, "Keep editing")).toBeFocused();
});

test.describe(() => {
  // eslint-disable-next-line playwright/no-skipped-test -- Only one engine.
  test.skip(
    ({ browserName }) => browserName !== "chromium",
    "Only Chromium can slow its processor.",
  );

  test("goes by the answers of the very moment on a slow processor", async ({
    page,
  }) => {
    const names = Array.from({ length: 500 }, (_, index) => `f${index}`);
    await openForm(page, page.request, { text: names });
    const first = page.getByRole("textbox", { name: "F0", exact: true });
    await first.focus();
    const session = await page.context().newCDPSession(page);
    await session.send("Emulation.setCPUThrottlingRate", { rate: 6 });

    // Neither waits for the page to have taken the one before.
    await Promise.all([
      page.keyboard.insertText("Ada"),
      page.keyboard.press("Escape"),
    ]);

    await expect(button(page, "Keep editing")).toBeFocused();
    await button(page, "Keep editing").click();
    await expect(first).toBeFocused();

    await first.press("ControlOrMeta+a");
    await Promise.all([
      page.keyboard.press("Delete"),
      page.keyboard.press("Escape"),
    ]);

    await expectGallery(page);
  });
});
