from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Default 50 per page; clients may request up to 1000 with ?page_size=."""
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 1000
