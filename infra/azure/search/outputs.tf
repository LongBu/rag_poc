output "search_service_id" {
  value = azurerm_search_service.corpus.id
}
output "search_endpoint" {
  value = "https://${azurerm_search_service.corpus.name}.search.windows.net"
}
output "location" {
  value = azurerm_search_service.corpus.location
}
