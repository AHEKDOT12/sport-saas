from celery import shared_task

from organizations.models import Organization

from .services import (
    build_aggregated_activity_analytics,
    calculate_daily_activity_features,
    close_stale_activity_alerts,
    generate_activity_alerts,
    generate_alerts_for_all_organizations,
    send_activity_notifications,
)


def get_organization(organization_slug):
    if not organization_slug:
        return None

    return Organization.objects.get(slug=organization_slug, is_active=True)


@shared_task(name='activity_detection.calculate_daily_activity_features')
def calculate_daily_activity_features_task(organization_slug=None):
    features = calculate_daily_activity_features(
        organization=get_organization(organization_slug),
    )

    return {'calculated': len(features)}


@shared_task(name='activity_detection.generate_activity_alerts')
def generate_activity_alerts_task(organization_slug=None):
    organization = get_organization(organization_slug)

    if organization is None:
        alerts = generate_alerts_for_all_organizations()
    else:
        alerts = generate_activity_alerts(organization)

    return {'alerts': len(alerts)}


@shared_task(name='activity_detection.close_stale_activity_alerts')
def close_stale_activity_alerts_task(organization_slug=None, days=30):
    closed = close_stale_activity_alerts(
        organization=get_organization(organization_slug),
        days=days,
    )

    return {'closed': len(closed)}


@shared_task(name='activity_detection.send_activity_notifications')
def send_activity_notifications_task(organization_slug=None):
    sent = send_activity_notifications(
        organization=get_organization(organization_slug),
    )

    return {'sent': sent}


@shared_task(name='activity_detection.build_aggregated_activity_analytics')
def build_aggregated_activity_analytics_task(organization_slug=None):
    analytics = build_aggregated_activity_analytics(
        organization=get_organization(organization_slug),
    )

    return {'organizations': len(analytics), 'analytics': analytics}
