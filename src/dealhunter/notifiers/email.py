import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from loguru import logger

from ..core.models import Product, FilterRule, MatchResult


class EmailNotifier:
    def __init__(
        self,
        smtp_host: str = "smtp.gmail.com",
        smtp_port: int = 587,
        username: str = "",
        password: str = "",
        from_email: str = "",
        to_email: str = "",
    ):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_email = from_email or username
        self.to_email = to_email

    def send_match_alert(self, match: MatchResult) -> bool:
        if not all([self.username, self.password, self.to_email]):
            logger.warning("Email notifier not configured (missing credentials). Skipping send.")
            return False

        product = match.product
        rule = match.rule

        subject = f"🎯 DealHunter: {product.title[:60]} - ${product.price_cents/100:,.0f}"

        html_body = self._build_html_email(product, rule, match)
        text_body = self._build_text_email(product, rule, match)

        return self._send_email(subject, html_body, text_body)

    def send_restock_alert(self, product: Product, rule: FilterRule) -> bool:
        if not all([self.username, self.password, self.to_email]):
            return False

        subject = f"🔄 Restock: {product.title[:60]} - Disponible!"
        html_body = f"""
        <html><body>
        <h2>🔄 Producto volvió a stock</h2>
        <p><strong>{product.title}</strong></p>
        <p>Precio: ${product.price_cents/100:,.0f} {product.currency}</p>
        <p><a href="{product.url}">Ver producto</a></p>
        <p>Regla: {rule.id}</p>
        </body></html>
        """
        text_body = f"Restock: {product.title} - ${product.price_cents/100:,.0f} - {product.url}"
        return self._send_email(subject, html_body, text_body)

    def send_new_drop_alert(self, product: Product, rule: FilterRule) -> bool:
        if not all([self.username, self.password, self.to_email]):
            return False

        subject = f"🆕 Drop nuevo: {product.title[:60]}"
        html_body = f"""
        <html><body>
        <h2>🆕 Nuevo drop detectado</h2>
        <p><strong>{product.title}</strong></p>
        <p>Precio: ${product.price_cents/100:,.0f} {product.currency}</p>
        <p><a href="{product.url}">Ver producto</a></p>
        <p>Regla: {rule.id}</p>
        </body></html>
        """
        text_body = f"Nuevo drop: {product.title} - ${product.price_cents/100:,.0f} - {product.url}"
        return self._send_email(subject, html_body, text_body)

    def _build_html_email(self, product: Product, rule: FilterRule, match: MatchResult) -> str:
        discount_str = f" ({product.discount_pct}% OFF)" if product.discount_pct else ""
        original_str = f"<s>${product.original_price_cents/100:,.0f}</s> " if product.original_price_cents else ""

        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <div style="background: #1a1a2e; color: #eee; padding: 20px; border-radius: 8px 8px 0 0;">
                <h1 style="margin: 0;">🎯 DealHunter Alert</h1>
                <p style="margin: 5px 0;">Regla: <code>{rule.id}</code> | Score: {match.match_score:.0%}</p>
            </div>
            <div style="border: 1px solid #ddd; padding: 20px; border-radius: 0 0 8px 8px;">
                <h2 style="margin-top: 0;">{product.title}</h2>
                <p style="font-size: 24px; font-weight: bold; color: #e94560;">
                    {original_str}${product.price_cents/100:,.0f} {product.currency}{discount_str}
                </p>
                {f'<p><img src="{product.image_url}" alt="Product" style="max-width: 100%; height: auto; border-radius: 4px;"></p>' if product.image_url else ''}
                <p><a href="{product.url}" style="background: #e94560; color: white; padding: 12px 24px; text-decoration: none; border-radius: 4px; display: inline-block;">Ver en tienda</a></p>
                <hr style="margin: 20px 0;">
                <p style="color: #666; font-size: 12px;">
                    Match layers: {', '.join(match.matched_layers)}<br>
                    Sitio: {product.site_name} ({product.site_subdomain})<br>
                    Scraped: {product.scraped_at.strftime('%Y-%m-%d %H:%M:%S')} UTC
                </p>
            </div>
        </body>
        </html>
        """

    def _build_text_email(self, product: Product, rule: FilterRule, match: MatchResult) -> str:
        lines = [
            f"DealHunter Alert - Regla: {rule.id}",
            f"",
            f"Producto: {product.title}",
            f"Precio: ${product.price_cents/100:,.0f} {product.currency}",
        ]
        if product.original_price_cents:
            lines.append(f"Precio original: ${product.original_price_cents/100:,.0f}")
        if product.discount_pct:
            lines.append(f"Descuento: {product.discount_pct}%")
        lines.extend([
            f"",
            f"Link: {product.url}",
            f"Sitio: {product.site_name} ({product.site_subdomain})",
            f"Match: {', '.join(match.matched_layers)}",
        ])
        return "\n".join(lines)

    def _send_email(self, subject: str, html_body: str, text_body: str) -> bool:
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.from_email
            msg['To'] = self.to_email
            msg.attach(MIMEText(text_body, 'plain', 'utf-8'))
            msg.attach(MIMEText(html_body, 'html', 'utf-8'))

            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)

            logger.info(f"Email sent: {subject}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False


email_notifier: Optional[EmailNotifier] = None


def get_email_notifier() -> Optional[EmailNotifier]:
    global email_notifier
    if email_notifier is None:
        import os
        email_notifier = EmailNotifier(
            username=os.getenv('DEALHUNTER_EMAIL_USER', ''),
            password=os.getenv('DEALHUNTER_EMAIL_PASS', ''),
            to_email=os.getenv('DEALHUNTER_EMAIL_TO', ''),
        )
    return email_notifier