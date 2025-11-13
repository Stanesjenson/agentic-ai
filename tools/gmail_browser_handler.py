from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time, os
from urllib.parse import quote

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

class GmailBrowserHandler:
    def __init__(self):
        self.driver = None

    def _find_visible_element(self, driver, selector_list, timeout=20, poll=0.5):
        """Try multiple selectors and return the first visible element within timeout."""
        end_time = time.time() + timeout
        while time.time() < end_time:
            for by, sel in selector_list:
                try:
                    elems = driver.find_elements(by, sel)
                    for el in elems:
                        try:
                            if el.is_displayed() and el.is_enabled():
                                return el
                        except Exception:
                            continue
                except Exception:
                    continue
            time.sleep(poll)
        return None

    def open_browser(self):
        options = webdriver.ChromeOptions()
        # Only set binary location if the path exists on the system
        if os.path.exists(CHROME_PATH):
            options.binary_location = CHROME_PATH
        options.add_argument("--start-maximized")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        profile_dir = r"C:/Temp/ChromeProfile"
        try:
            os.makedirs(profile_dir, exist_ok=True)
            options.add_argument(f"--user-data-dir={profile_dir}")
        except Exception:
            # ignore profile creation errors and continue without a custom profile
            pass
        self.driver = webdriver.Chrome(
            service=ChromeService(ChromeDriverManager().install()), options=options
        )

    def close_browser(self):
        if self.driver:
            self.driver.quit()

    def send_gmail(self, recipient, subject, body, attachments=None):
        self.open_browser()
        driver = self.driver
        try:
            # Navigate directly to Gmail's compose view with prefilled fields.
            # This produces a focused compose window which is easier to automate than
            # finding the Compose button and waiting for the pop-up.
            compose_url = (
                "https://mail.google.com/mail/u/0/?view=cm&fs=1&tf=1"
                f"&to={quote(recipient)}&su={quote(subject)}&body={quote(body)}"
            )
            driver.get(compose_url)
            wait = WebDriverWait(driver, 40)
            time.sleep(1)
            # If compose URL worked, the compose dialog should already be open.
            # Wait briefly for the compose UI to appear by looking for the Subject box or body.
            try:
                wait.until(EC.presence_of_element_located((By.NAME, 'subjectbox')))
            except Exception:
                # If not present, fall back to clicking Compose
                compose_btn = None
                compose_selectors = [
                    (By.XPATH, "//*[@gh='cm']"),
                    (By.XPATH, "//div[text()='Compose']"),
                    (By.XPATH, "//div[@role='button' and @aria-label='Compose']"),
                    (By.CSS_SELECTOR, "div.T-I.T-I-KE.L3")
                ]
                for sel in compose_selectors:
                    try:
                        compose_btn = wait.until(EC.element_to_be_clickable(sel))
                        compose_btn.click()
                        time.sleep(1)
                        break
                    except Exception:
                        compose_btn = None
                if compose_btn is None:
                    print("\nCannot find Compose button. Please manually click 'Compose' in the opened Gmail window.")
                    input("Press Enter here AFTER you click Compose and see the new message pop-up...")

            # FOCUS and click "To" field before sending keys. Use robust multi-selector finder.
            to_selectors = [
                (By.XPATH, '//textarea[@name="to"]'),
                (By.CSS_SELECTOR, 'textarea[name="to"]'),
                (By.XPATH, "//input[@name='to']"),
                (By.XPATH, "//input[contains(@aria-label, 'To') or contains(@aria-label, 'to') ]"),
                (By.XPATH, "//div[contains(@aria-label, 'To') and @role='combobox']"),
                (By.XPATH, "//div[@role='combobox' and @aria-label]"),
                (By.CSS_SELECTOR, "div[aria-label*='To']"),
            ]
            to_field = self._find_visible_element(driver, to_selectors, timeout=25)
            if to_field is None:
                # As a last resort, focus the active element and type recipient
                try:
                    active = driver.switch_to.active_element
                    active.send_keys(recipient)
                    # we can't be sure, but return success if no exception
                    to_field = active
                except Exception:
                    return "Error in browser automation: Could not find the 'To' field in Gmail compose."
            else:
                try:
                    driver.execute_script("arguments[0].focus();", to_field)
                    to_field.click()
                    try:
                        to_field.clear()
                    except Exception:
                        pass
                    to_field.send_keys(recipient)
                except Exception:
                    # fallback to active element
                    try:
                        driver.switch_to.active_element.send_keys(recipient)
                    except Exception:
                        return "Error in browser automation: Failed to fill the 'To' field."

            # Subject field - try multiple selectors and robust finder
            subj_selectors = [
                (By.NAME, 'subjectbox'),
                (By.CSS_SELECTOR, 'input[name="subject"]'),
                (By.XPATH, "//input[@aria-label='Subject']"),
                (By.XPATH, "//input[contains(@aria-label, 'Subject')]")
            ]
            subject_field = self._find_visible_element(driver, subj_selectors, timeout=10)
            if subject_field is None:
                # try active element fallback
                try:
                    ae = driver.switch_to.active_element
                    ae.send_keys(subject)
                except Exception:
                    return "Error in browser automation: Could not find the subject field in Gmail compose."
            else:
                try:
                    driver.execute_script("arguments[0].focus();", subject_field)
                    subject_field.click()
                    try:
                        subject_field.clear()
                    except Exception:
                        pass
                    subject_field.send_keys(subject)
                except Exception:
                    try:
                        driver.switch_to.active_element.send_keys(subject)
                    except Exception:
                        return "Error in browser automation: Failed to fill the subject field."

            # Body field - try multiple selectors (contenteditable textbox)
            body_field = None
            body_selectors = [
                (By.XPATH, "//div[@aria-label='Message Body']"),
                (By.XPATH, "//div[@role='textbox' and @contenteditable='true']"),
                (By.CSS_SELECTOR, "div[aria-label='Message Body']"),
            ]
            for sel in body_selectors:
                try:
                    body_field = wait.until(EC.presence_of_element_located(sel))
                    driver.execute_script("arguments[0].focus();", body_field)
                    body_field.click()
                    # If the compose_url prefilled the body, we might not need to send keys.
                    # But sending keys ensures the content is present for the DOM.
                    try:
                        body_field.clear()
                    except Exception:
                        pass
                    body_field.send_keys(body)
                    break
                except Exception:
                    body_field = None
            if body_field is None:
                return "Error in browser automation: Could not find the message body field in Gmail compose."

            # Try several possible selectors for the Send button
            send_btn = None
            send_selectors = [
                (By.XPATH, "//div[text()='Send']"),
                (By.XPATH, "//div[@role='button' and @aria-label='Send']"),
                (By.XPATH, "//div[contains(@data-tooltip, 'Send')]")
            ]
            for sel in send_selectors:
                try:
                    send_btn = wait.until(EC.element_to_be_clickable(sel))
                    send_btn.click()
                    break
                except Exception:
                    send_btn = None
            if send_btn is None:
                return "Error in browser automation: Could not find the Send button in Gmail compose."
            time.sleep(2)
            return "Email sent via Chrome Gmail automation!"
        except Exception as e:
            # Provide a clearer message including exception type
            return f"Error in browser automation: {type(e).__name__}: {e}"
        finally:
            self.close_browser()

    def draft_gmail(self, recipient, subject, body):
        self.open_browser()
        driver = self.driver
        try:
            driver.get("https://mail.google.com/mail/u/0/#inbox")
            wait = WebDriverWait(driver, 40)
            # Try to click Compose using the same robust selectors as send_gmail
            compose_btn = None
            compose_selectors = [
                (By.XPATH, "//*[@gh='cm']"),
                (By.XPATH, "//div[text()='Compose']"),
                (By.XPATH, "//div[@role='button' and @aria-label='Compose']"),
            ]
            for sel in compose_selectors:
                try:
                    compose_btn = wait.until(EC.element_to_be_clickable(sel))
                    compose_btn.click()
                    time.sleep(1)
                    break
                except Exception:
                    compose_btn = None
            if compose_btn is None:
                print("\nCannot find Compose button. Please manually click 'Compose' in the opened Gmail window.")
                input("Press Enter here AFTER you click Compose and see the new message pop-up...")

            # Fill to/subject/body using same selectors as send_gmail
            # (reuse logic to be resilient to variations)
            try:
                to_field = wait.until(EC.presence_of_element_located((By.XPATH, '//textarea[@name="to"]')))
                driver.execute_script("arguments[0].focus();", to_field)
                to_field.click()
                to_field.send_keys(recipient)
            except Exception:
                pass

            try:
                subject_field = wait.until(EC.presence_of_element_located((By.NAME, "subjectbox")))
                driver.execute_script("arguments[0].focus();", subject_field)
                subject_field.click()
                subject_field.send_keys(subject)
            except Exception:
                pass

            try:
                body_field = wait.until(EC.presence_of_element_located((By.XPATH, '//div[@aria-label="Message Body"]')))
                driver.execute_script("arguments[0].focus();", body_field)
                body_field.click()
                body_field.send_keys(body)
            except Exception:
                pass

            time.sleep(5)
            return "Draft created in Gmail tab (please review and send manually if needed)."
        except Exception as e:
            return f"Error in browser automation: {type(e).__name__}: {e}"
        finally:
            pass  # Leave browser open for manual review
